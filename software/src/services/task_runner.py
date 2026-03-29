"""
task_runner.py

无 FastAPI 依赖的核心执行层，供 CLI Job 脚本与 HTTP API 共同调用。
"""

import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from models.plant import Plant, SensorData
from core.alert import check_alerts
from core.decision import make_decision
from core.growth import analyze_growth
from services.data_service import (
    create_task_run,
    get_latest_growth_snapshot,
    get_plant_by_id,
    get_plants_by_device,
    get_sensor_by_device,
    get_task_run_by_id,
    get_task_run_by_key,
    insert_action_log,
    insert_alert,
    insert_growth_snapshot,
    insert_sensor_data,
    is_in_cooldown,
    list_recent_alerts,
    list_sensor_history_by_device,
    mark_task_run_failed,
    mark_task_run_success,
    upsert_cooldown,
)

logger = logging.getLogger("plantcare.scheduler")
logging.basicConfig(level=logging.INFO)

ALERT_COOLDOWN_SECONDS = int(os.getenv("ALERT_COOLDOWN_SECONDS", "600"))
DECISION_COOLDOWN_SECONDS = int(os.getenv("DECISION_COOLDOWN_SECONDS", "600"))
DEFAULT_MAX_ATTEMPTS = int(os.getenv("TASK_MAX_ATTEMPTS", "3"))

# In-process metrics (reset on restart; per-process only)
TASK_METRICS: Dict[str, int] = {
    "total": 0,
    "success": 0,
    "failed": 0,
    "retrying": 0,
    "idempotent_hit": 0,
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_window_to_seconds(window: str) -> int:
    """支持形如 7d / 24h / 30m，解析失败默认返回 7 天。"""
    try:
        window = window.strip().lower()
        num = int(window[:-1])
        unit = window[-1]
        if unit == "d":
            return num * 24 * 60 * 60
        if unit == "h":
            return num * 60 * 60
        if unit == "m":
            return num * 60
    except Exception:
        pass
    return 7 * 24 * 60 * 60


def log_step(
    trace_id: str,
    run_id: str,
    job_name: str,
    step: str,
    start_ms: float,
    result: str,
    error_code: Optional[str] = None,
) -> None:
    duration_ms = int((time.time() - start_ms) * 1000)
    logger.info(
        "task_step trace_id=%s run_id=%s job_name=%s step=%s duration_ms=%s result=%s error_code=%s",
        trace_id,
        run_id,
        job_name,
        step,
        duration_ms,
        result,
        error_code or "",
    )


class TelemetryInput:
    """Thin wrapper – avoids Pydantic/FastAPI dependency in CLI context."""

    def __init__(self, data: Dict[str, Any]) -> None:
        self.timestamp: int = int(data["timestamp"])
        self.soil_humidity: float = float(data["soil_humidity"])
        self.soil_temperature: float = float(data["soil_temperature"])
        self.air_temperature: float = float(data["air_temperature"])
        self.air_humidity: float = float(data["air_humidity"])
        self.light_lux: float = float(data["light_lux"])
        self.co2: float = float(data["co2"])
        self.tank_level: float = float(data["tank_level"])

    def to_sensor_data(self, device_id: str) -> SensorData:
        return SensorData(
            device_id=device_id,
            timestamp=self.timestamp,
            soil_humidity=self.soil_humidity,
            soil_temperature=self.soil_temperature,
            air_temperature=self.air_temperature,
            air_humidity=self.air_humidity,
            light_lux=self.light_lux,
            co2=self.co2,
            tank_level=self.tank_level,
        )

    def model_dump(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "soil_humidity": self.soil_humidity,
            "soil_temperature": self.soil_temperature,
            "air_temperature": self.air_temperature,
            "air_humidity": self.air_humidity,
            "light_lux": self.light_lux,
            "co2": self.co2,
            "tank_level": self.tank_level,
        }


def process_telemetry_pipeline(
    device_id: str,
    telemetry: TelemetryInput,
    trace_id: str,
    run_id: str,
    job_name: str = "process_telemetry",
) -> Dict[str, Any]:
    step_ts = time.time()
    inserted_id = insert_sensor_data(device_id, telemetry.model_dump())
    latest = get_sensor_by_device(device_id)
    log_step(trace_id, run_id, job_name, "insert_sensor_data", step_ts, "ok")

    window_size = 14
    step_ts = time.time()
    sensors_hist = list_sensor_history_by_device(device_id, limit=window_size)
    plants = get_plants_by_device(device_id)
    log_step(trace_id, run_id, job_name, "fetch_context", step_ts, "ok")

    snapshots = 0
    alerts_count = 0
    actions_count = 0
    if latest and sensors_hist:
        sensors_objs = [SensorData(**s) for s in sensors_hist]
        window_start_ts = sensors_objs[0].timestamp
        window_end_ts = sensors_objs[-1].timestamp
        latest_sensor_obj = sensors_objs[-1]
        for plant in plants:
            plant_obj = Plant(**plant)

            step_ts = time.time()
            snapshot = analyze_growth(plant_obj, sensors_objs)
            insert_growth_snapshot(
                plant_id=plant_obj.id,
                device_id=device_id,
                window_start_ts=window_start_ts,
                window_end_ts=window_end_ts,
                snapshot=snapshot,
            )
            snapshots += 1
            log_step(trace_id, run_id, job_name, "growth_snapshot", step_ts, "ok")

            step_ts = time.time()
            plant_alerts = check_alerts(plant_obj, latest_sensor_obj)
            for a in plant_alerts:
                key = a.alert_type
                if not is_in_cooldown(plant_obj.id, "alert", key, ALERT_COOLDOWN_SECONDS):
                    insert_alert(plant_id=plant_obj.id, device_id=device_id, alert_payload=a.model_dump())
                    upsert_cooldown(plant_obj.id, "alert", key)
                    alerts_count += 1
            log_step(trace_id, run_id, job_name, "alerts", step_ts, "ok")

            step_ts = time.time()
            decision = make_decision(plant_obj, latest_sensor_obj)
            for d in decision.get("decisions", []):
                action_key = d["action"]
                if not is_in_cooldown(plant_obj.id, "decision", action_key, DECISION_COOLDOWN_SECONDS):
                    insert_action_log(
                        plant_id=plant_obj.id,
                        device_id=device_id,
                        action_payload={
                            "action_type": d["action"],
                            "trigger_reason": d["reason"],
                            "start_time": decision["timestamp"],
                            "duration": d.get("duration"),
                            "result": d.get("detail"),
                        },
                    )
                    upsert_cooldown(plant_obj.id, "decision", action_key)
                    actions_count += 1
            log_step(trace_id, run_id, job_name, "decisions", step_ts, "ok")

    return {
        "ok": True,
        "inserted_id": inserted_id,
        "latest_sensor": latest,
        "snapshot_count": snapshots,
        "alert_count": alerts_count,
        "action_count": actions_count,
        "processed_at": utc_now_iso(),
    }


def build_mood_context(plant_id: str, window: str = "7d") -> Dict[str, Any]:
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise ValueError(f"Plant not found: {plant_id}")

    device_id = plant["device_id"]
    latest_sensor = get_sensor_by_device(device_id)
    if not latest_sensor:
        raise ValueError(f"Sensor data not found for device: {device_id}")

    latest_sensor_obj = SensorData(**latest_sensor)
    plant_obj = Plant(**plant)

    delta_seconds = parse_window_to_seconds(window)
    now_ts = int(latest_sensor["timestamp"])
    start_ts = now_ts - delta_seconds
    all_hist = list_sensor_history_by_device(device_id, limit=200)
    hist_window = [s for s in all_hist if int(s["timestamp"]) >= start_ts]
    if len(hist_window) < 2:
        hist_window = all_hist[-14:]
    sensors_objs = [SensorData(**s) for s in hist_window]

    analysis = analyze_growth(plant_obj, sensors_objs)
    alerts = check_alerts(plant_obj, latest_sensor_obj)
    decision = make_decision(plant_obj, latest_sensor_obj)
    recommended_actions = decision.get("decisions", [])
    recommended_action = decision.get("recommended_action", "none")
    prompt = (
        "你是园艺助理。根据以下结构化上下文为这株植物生成一句\"心情\"。"
        "要求：语气温柔鼓励；不要编造具体传感器数值；优先提及健康状态/成长阶段、最关键告警与推荐干预。"
    )

    return {
        "plant_id": plant_id,
        "plant_name": plant["name"],
        "generated_at": utc_now_iso(),
        "context": {
            "analysis": {
                "health_score": analysis["health_score"],
                "trend": analysis["trend"],
                "growth_stage_result": analysis["growth_stage_result"],
            },
            "active_alerts": [a.model_dump() for a in alerts],
            "recommended_actions": recommended_actions,
            "recommended_action": recommended_action,
            "latest_sensor": {
                "soil_humidity": latest_sensor_obj.soil_humidity,
                "soil_temperature": latest_sensor_obj.soil_temperature,
                "air_temperature": latest_sensor_obj.air_temperature,
                "air_humidity": latest_sensor_obj.air_humidity,
                "light_lux": latest_sensor_obj.light_lux,
            },
        },
        "mood_prompt": prompt,
        "for_openclaw": {
            "prompt_template": prompt,
            "input_json": {
                "health_status": analysis["health_score"]["status"],
                "growth_stage_result": analysis["growth_stage_result"],
                "top_alerts": sorted(
                    [a.model_dump() for a in alerts],
                    key=lambda x: 0 if x["severity"] == "critical" else (1 if x["severity"] == "warning" else 2),
                )[:3],
                "recommended_action": recommended_action,
            },
        },
    }


def run_task(
    job_name: str,
    run_key: str,
    payload: Dict[str, Any],
    trigger_source: str = "openclaw",
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> Dict[str, Any]:
    """
    幂等任务执行入口。同 run_key 重复调用直接返回历史结果。
    成功返回 {"status": "success", "idempotent": bool, "task_run": {...}, "result": {...}}
    失败抛出 RuntimeError，调用方捕获后封装为 {"status": "failed", "error": ...}
    """
    TASK_METRICS["total"] += 1
    existing = get_task_run_by_key(run_key)
    if existing:
        TASK_METRICS["idempotent_hit"] += 1
        return {"status": "success", "idempotent": True, "task_run": existing}

    run_id = str(uuid.uuid4())
    trace_id = str(uuid.uuid4())
    task_run = create_task_run(
        run_id=run_id,
        job_name=job_name,
        run_key=run_key,
        trace_id=trace_id,
        trigger_source=trigger_source,
        payload=payload,
        max_attempts=max_attempts,
    )

    step_ts = time.time()
    try:
        if job_name == "process_telemetry":
            telemetry = TelemetryInput(payload["telemetry"])
            result = process_telemetry_pipeline(payload["device_id"], telemetry, trace_id, run_id, job_name)
        elif job_name == "generate_mood_context":
            result = build_mood_context(payload["plant_id"], payload.get("window", "7d"))
        else:
            raise ValueError(f"Unsupported job_name: {job_name}")

        mark_task_run_success(run_id, result)
        TASK_METRICS["success"] += 1
        log_step(trace_id, run_id, job_name, "task_done", step_ts, "success")
    except Exception as e:
        retry_delay_seconds = 2 ** int(task_run["attempt"])
        updated = mark_task_run_failed(run_id, str(e), retry_delay_seconds=retry_delay_seconds)
        status = updated.get("status", "failed")
        if status == "retrying":
            TASK_METRICS["retrying"] += 1
        else:
            TASK_METRICS["failed"] += 1
        log_step(trace_id, run_id, job_name, "task_done", step_ts, status, "task_error")
        raise RuntimeError(str(e)) from e

    final = get_task_run_by_id(run_id)
    return {"status": "success", "idempotent": False, "task_run": final, "result": result}
