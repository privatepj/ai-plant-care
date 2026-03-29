from fastapi import FastAPI, HTTPException, Request, Form, Header
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import sys
import os
from pathlib import Path
import io
from datetime import datetime, timezone
import logging
import uuid
import time
from typing import Optional, Dict, Any
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.plant import Plant, SensorData, Device, Alert, ActionLog
from core.health_score import calculate_health_score
from core.decision import make_decision
from core.alert import check_alerts
from core.growth import analyze_growth
from services.data_service import (
    get_plants,
    get_devices,
    get_sensor_by_device,
    get_plant_by_id,
    bind_plant_to_device,
    insert_sensor_data,
    list_sensor_history_by_device,
    get_plants_by_device,
    insert_growth_snapshot,
    get_latest_growth_snapshot,
    list_growth_snapshots,
    insert_alert,
    list_recent_alerts,
    insert_action_log,
    list_recent_action_logs,
    create_task_run,
    get_task_run_by_key,
    get_task_run_by_id,
    mark_task_run_success,
    mark_task_run_failed,
    is_in_cooldown,
    upsert_cooldown,
)

app = FastAPI(title="AI植物养护系统 API", version="1.0.0")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
logger = logging.getLogger("plantcare.scheduler")
logging.basicConfig(level=logging.INFO)

OPENCLAW_TASK_TOKEN = os.getenv("OPENCLAW_TASK_TOKEN", "")
DEFAULT_MAX_ATTEMPTS = int(os.getenv("TASK_MAX_ATTEMPTS", "3"))
ALERT_COOLDOWN_SECONDS = int(os.getenv("ALERT_COOLDOWN_SECONDS", "600"))
DECISION_COOLDOWN_SECONDS = int(os.getenv("DECISION_COOLDOWN_SECONDS", "600"))
TASK_METRICS = {"total": 0, "success": 0, "failed": 0, "retrying": 0, "idempotent_hit": 0}

@app.get("/")
def root():
    return {"message": "AI植物养护系统 API", "version": "1.0.0"}

@app.get("/api/plants")
def list_plants():
    """获取植物列表"""
    plants = get_plants()
    return {"total": len(plants), "plants": plants}


class BindDeviceBody(BaseModel):
    device_id: str


class TelemetryBody(BaseModel):
    timestamp: int
    soil_humidity: float
    soil_temperature: float
    air_temperature: float
    air_humidity: float
    light_lux: float
    co2: float
    tank_level: float


class TaskTelemetryBody(BaseModel):
    run_key: str
    device_id: str
    telemetry: TelemetryBody
    trigger_source: str = "openclaw"
    max_attempts: int = DEFAULT_MAX_ATTEMPTS


class TaskMoodBody(BaseModel):
    run_key: str
    plant_id: str
    window: str = "7d"
    trigger_source: str = "openclaw"
    max_attempts: int = DEFAULT_MAX_ATTEMPTS


class RetryTaskBody(BaseModel):
    run_id: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_openclaw_token(x_openclaw_token: Optional[str]) -> None:
    if OPENCLAW_TASK_TOKEN and x_openclaw_token != OPENCLAW_TASK_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid OpenClaw token")


def _log_step(trace_id: str, run_id: str, job_name: str, step: str, start_ms: float, result: str, error_code: Optional[str] = None):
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


def _process_telemetry_pipeline(device_id: str, body: TelemetryBody, trace_id: str, run_id: str, job_name: str) -> Dict[str, Any]:
    step_ts = time.time()
    inserted_id = insert_sensor_data(device_id, body.model_dump())
    latest = get_sensor_by_device(device_id)
    _log_step(trace_id, run_id, job_name, "insert_sensor_data", step_ts, "ok")

    window_size = 14
    step_ts = time.time()
    sensors_hist = list_sensor_history_by_device(device_id, limit=window_size)
    plants = get_plants_by_device(device_id)
    _log_step(trace_id, run_id, job_name, "fetch_context", step_ts, "ok")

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
            _log_step(trace_id, run_id, job_name, "growth_snapshot", step_ts, "ok")

            step_ts = time.time()
            plant_alerts = check_alerts(plant_obj, latest_sensor_obj)
            for a in plant_alerts:
                key = a.alert_type
                if not is_in_cooldown(plant_obj.id, "alert", key, ALERT_COOLDOWN_SECONDS):
                    insert_alert(plant_id=plant_obj.id, device_id=device_id, alert_payload=a.model_dump())
                    upsert_cooldown(plant_obj.id, "alert", key)
                    alerts_count += 1
            _log_step(trace_id, run_id, job_name, "alerts", step_ts, "ok")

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
            _log_step(trace_id, run_id, job_name, "decisions", step_ts, "ok")

    return {
        "ok": True,
        "inserted_id": inserted_id,
        "latest_sensor": latest,
        "snapshot_count": snapshots,
        "alert_count": alerts_count,
        "action_count": actions_count,
        "processed_at": _utc_now_iso(),
    }


def _build_mood_context(plant_id: str, window: str = "7d") -> Dict[str, Any]:
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")

    device_id = plant["device_id"]
    latest_sensor = get_sensor_by_device(device_id)
    if not latest_sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")

    latest_sensor_obj = SensorData(**latest_sensor)
    plant_obj = Plant(**plant)

    delta_seconds = _parse_window_to_seconds(window)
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
        "你是园艺助理。根据以下结构化上下文为这株植物生成一句“心情”。"
        "要求：语气温柔鼓励；不要编造具体传感器数值；优先提及健康状态/成长阶段、最关键告警与推荐干预。"
    )

    return {
        "plant_id": plant_id,
        "plant_name": plant["name"],
        "generated_at": _utc_now_iso(),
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


def _run_task(job_name: str, run_key: str, payload: Dict[str, Any], trigger_source: str, max_attempts: int) -> Dict[str, Any]:
    TASK_METRICS["total"] += 1
    existing = get_task_run_by_key(run_key)
    if existing:
        TASK_METRICS["idempotent_hit"] += 1
        return {"idempotent": True, "task_run": existing}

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
            result = _process_telemetry_pipeline(payload["device_id"], TelemetryBody(**payload["telemetry"]), trace_id, run_id, job_name)
        elif job_name == "generate_mood_context":
            result = _build_mood_context(payload["plant_id"], payload.get("window", "7d"))
        else:
            raise ValueError("Unsupported job_name")
        mark_task_run_success(run_id, result)
        TASK_METRICS["success"] += 1
        _log_step(trace_id, run_id, job_name, "task_done", step_ts, "success")
    except Exception as e:
        retry_delay_seconds = 2 ** int(task_run["attempt"])
        updated = mark_task_run_failed(run_id, str(e), retry_delay_seconds=retry_delay_seconds)
        status = updated.get("status", "failed")
        if status == "retrying":
            TASK_METRICS["retrying"] += 1
        else:
            TASK_METRICS["failed"] += 1
        _log_step(trace_id, run_id, job_name, "task_done", step_ts, status, "task_error")
        raise HTTPException(status_code=500, detail={"run_id": run_id, "status": status, "error": str(e), "next_retry_at": updated.get("next_retry_at")})

    final = get_task_run_by_id(run_id)
    return {"idempotent": False, "task_run": final}


@app.post("/api/plants/{plant_id}/bind-device")
def bind_device_api(plant_id: str, body: BindDeviceBody):
    """绑定设备到花朵（持久化到 SQLite）"""
    # 简单校验：device_id 必须存在
    devices = get_devices()
    if not any(d["id"] == body.device_id for d in devices):
        raise HTTPException(status_code=404, detail="Device not found")

    updated = bind_plant_to_device(plant_id, body.device_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Plant not found")
    return updated

@app.get("/api/plants/{plant_id}")
def get_plant(plant_id: str):
    """获取植物详情"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant

@app.get("/api/plants/{plant_id}/health")
def get_plant_health(plant_id: str):
    """获取植物健康度评分"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    sensor = get_sensor_by_device(plant["device_id"])
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    
    plant_obj = Plant(**plant)
    sensor_obj = SensorData(**sensor)
    health = calculate_health_score(plant_obj, sensor_obj)
    return health

@app.get("/api/plants/{plant_id}/decision")
def get_plant_decision(plant_id: str):
    """获取养护决策"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    sensor = get_sensor_by_device(plant["device_id"])
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    
    plant_obj = Plant(**plant)
    sensor_obj = SensorData(**sensor)
    decision = make_decision(plant_obj, sensor_obj)
    return decision

@app.get("/api/devices")
def list_devices():
    """获取设备列表"""
    devices = get_devices()
    return {"total": len(devices), "devices": devices}


@app.get("/web/plants/bind", response_class=HTMLResponse)
def bind_page(request: Request):
    """设备-花朵绑定页面"""
    return templates.TemplateResponse(
        "bind.html",
        {
            "request": request,
            "plants": get_plants(),
            "devices": get_devices(),
        },
    )


@app.post("/web/plants/{plant_id}/bind-device")
def bind_device_web(plant_id: str, device_id: str = Form(...)):
    bind_plant_to_device(plant_id, device_id)
    return RedirectResponse(url="/web/plants/bind", status_code=303)

@app.get("/api/sensors/{device_id}")
def get_sensor_data(device_id: str):
    """获取传感器数据"""
    sensor = get_sensor_by_device(device_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    return sensor


@app.post("/api/devices/{device_id}/telemetry")
def post_telemetry(device_id: str, body: TelemetryBody):
    """设备上报传感器数据（持久化到 SQLite）"""
    # 简单校验：device_id 必须存在
    devices = get_devices()
    if not any(d["id"] == device_id for d in devices):
        raise HTTPException(status_code=404, detail="Device not found")

    run_id = str(uuid.uuid4())
    trace_id = str(uuid.uuid4())
    return _process_telemetry_pipeline(device_id, body, trace_id, run_id, "api_telemetry")


@app.get("/api/devices/{device_id}/telemetry/export.xlsx")
def export_device_telemetry_excel(device_id: str, limit: int = 200):
    """导出设备最近 N 条传感器数据为 Excel"""
    history = list_sensor_history_by_device(device_id, limit=limit)

    # 如果没有数据，仍然返回一个空表，便于前端处理
    try:
        from openpyxl import Workbook
    except ImportError as e:
        raise HTTPException(status_code=500, detail="openpyxl not installed") from e

    wb = Workbook()
    ws = wb.active
    ws.title = "telemetry"
    headers = [
        "timestamp",
        "soil_humidity",
        "soil_temperature",
        "air_temperature",
        "air_humidity",
        "light_lux",
        "co2",
        "tank_level",
    ]
    ws.append(headers)

    for row in history:
        ws.append(
            [
                row["timestamp"],
                row["soil_humidity"],
                row["soil_temperature"],
                row["air_temperature"],
                row["air_humidity"],
                row["light_lux"],
                row["co2"],
                row["tank_level"],
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"{device_id}_telemetry_{limit}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )

@app.get("/api/alerts")
def list_alerts():
    """获取告警列表"""
    alerts = []
    for plant in get_plants():
        sensor = get_sensor_by_device(plant["device_id"])
        if sensor:
            plant_obj = Plant(**plant)
            sensor_obj = SensorData(**sensor)
            plant_alerts = check_alerts(plant_obj, sensor_obj)
            alerts.extend([a.model_dump() for a in plant_alerts])
    return {"total": len(alerts), "alerts": alerts}

@app.get("/api/stats/{device_id}")
def get_stats(device_id: str):
    """获取设备统计"""
    sensor = get_sensor_by_device(device_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Device not found")
    return {
        "device_id": device_id,
        "soil_humidity": sensor["soil_humidity"],
        "soil_temperature": sensor["soil_temperature"],
        "air_temperature": sensor["air_temperature"],
        "air_humidity": sensor["air_humidity"],
        "light_lux": sensor["light_lux"],
        "tank_level": sensor["tank_level"]
    }


@app.get("/api/plants/{plant_id}/growth")
def get_plant_growth(plant_id: str, window_size: int = 14):
    """获取植物最新生长分析快照（来自 SQLite）"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")

    latest_snapshot = get_latest_growth_snapshot(plant_id)
    if latest_snapshot:
        return latest_snapshot

    # 如果快照尚未生成：基于最近历史计算并落库
    device_id = plant["device_id"]
    sensors_hist = list_sensor_history_by_device(device_id, limit=window_size)
    if not sensors_hist:
        raise HTTPException(status_code=404, detail="Sensor history not found")

    plant_obj = Plant(**plant)
    sensors_objs = [SensorData(**s) for s in sensors_hist]
    snapshot = analyze_growth(plant_obj, sensors_objs)
    insert_growth_snapshot(
        plant_id=plant_obj.id,
        device_id=device_id,
        window_start_ts=sensors_objs[0].timestamp,
        window_end_ts=sensors_objs[-1].timestamp,
        snapshot=snapshot,
    )
    return get_latest_growth_snapshot(plant_id)


@app.get("/api/plants/{plant_id}/growth-history")
def get_plant_growth_history(plant_id: str, limit: int = 10):
    """获取植物生长分析快照历史（最近 N 条）"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    return {"total": len(list_growth_snapshots(plant_id, limit=limit)), "snapshots": list_growth_snapshots(plant_id, limit=limit)}


def _parse_window_to_seconds(window: str) -> int:
    """
    支持形如：7d / 24h / 30m
    如果解析失败则默认返回 7 天。
    """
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


@app.get("/api/plants/{plant_id}/mood-context")
def get_mood_context(plant_id: str, window: str = "7d"):
    """
    给 OpenClaw 的“心情生成上下文”（不在后端直接生成最终文本）。
    返回结构化数据 + 一个可选的 mood_prompt 供 LLM 使用。
    """
    return _build_mood_context(plant_id, window)


@app.post("/api/tasks/process-telemetry")
def task_process_telemetry(body: TaskTelemetryBody, x_openclaw_token: Optional[str] = Header(default=None)):
    _require_openclaw_token(x_openclaw_token)
    devices = get_devices()
    if not any(d["id"] == body.device_id for d in devices):
        raise HTTPException(status_code=404, detail="Device not found")
    return _run_task(
        job_name="process_telemetry",
        run_key=body.run_key,
        payload={"device_id": body.device_id, "telemetry": body.telemetry.model_dump()},
        trigger_source=body.trigger_source,
        max_attempts=body.max_attempts,
    )


@app.post("/api/tasks/generate-mood-context")
def task_generate_mood_context(body: TaskMoodBody, x_openclaw_token: Optional[str] = Header(default=None)):
    _require_openclaw_token(x_openclaw_token)
    return _run_task(
        job_name="generate_mood_context",
        run_key=body.run_key,
        payload={"plant_id": body.plant_id, "window": body.window},
        trigger_source=body.trigger_source,
        max_attempts=body.max_attempts,
    )


@app.get("/api/tasks/{run_id}")
def get_task_run(run_id: str, x_openclaw_token: Optional[str] = Header(default=None)):
    _require_openclaw_token(x_openclaw_token)
    task = get_task_run_by_id(run_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task run not found")
    return task


@app.post("/api/tasks/retry")
def retry_task_run(body: RetryTaskBody, x_openclaw_token: Optional[str] = Header(default=None)):
    _require_openclaw_token(x_openclaw_token)
    task = get_task_run_by_id(body.run_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task run not found")
    if task["status"] not in ("failed", "retrying"):
        raise HTTPException(status_code=400, detail="Task status does not support retry")
    payload = task.get("payload_json")
    if not payload:
        raise HTTPException(status_code=400, detail="Task payload missing")
    parsed_payload = json.loads(payload)
    return _run_task(
        job_name=task["job_name"],
        run_key=f'{task["run_key"]}-replay-{uuid.uuid4()}',
        payload=parsed_payload,
        trigger_source="manual_retry",
        max_attempts=task["max_attempts"],
    )


@app.get("/api/tasks/metrics")
def get_task_metrics(x_openclaw_token: Optional[str] = Header(default=None)):
    _require_openclaw_token(x_openclaw_token)
    return {"generated_at": _utc_now_iso(), "metrics": TASK_METRICS}


@app.get("/web/devices/{device_id}/telemetry", response_class=HTMLResponse)
def device_telemetry_page(request: Request, device_id: str, limit: int = 100):
    device = next((d for d in get_devices() if d["id"] == device_id), None)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    history = list_sensor_history_by_device(device_id, limit=limit)
    return templates.TemplateResponse(
        "device_telemetry.html",
        {"request": request, "device": device, "history": history, "limit": limit},
    )


@app.get("/web/plants/{plant_id}/growth", response_class=HTMLResponse)
def plant_growth_page(request: Request, plant_id: str):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")

    snapshot = get_latest_growth_snapshot(plant_id)
    recent = list_growth_snapshots(plant_id, limit=5)
    return templates.TemplateResponse(
        "plant_growth.html",
        {"request": request, "plant": plant, "snapshot": snapshot, "recent": recent},
    )


@app.get("/web/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, recent_limit: int = 10):
    """后台管理首页总览（无需登录/权限）"""
    devices = get_devices()
    plants = get_plants()

    devices_with_latest = []
    for d in devices:
        latest_sensor = get_sensor_by_device(d["id"])
        devices_with_latest.append({**d, "latest_sensor": latest_sensor})

    plants_rows = []
    for p in plants:
        sensor = get_sensor_by_device(p["device_id"])
        health = None
        if sensor:
            health = calculate_health_score(Plant(**p), SensorData(**sensor))

        latest_snapshot = get_latest_growth_snapshot(p["id"])
        plants_rows.append(
            {
                **p,
                "health": health,
                "latest_snapshot": latest_snapshot,
            }
        )

    # 聚合最近告警/动作日志（来自落库数据）
    severity_counts = {"critical": 0, "warning": 0, "info": 0}
    all_alerts = []
    all_actions = []

    for p in plants:
        plant_id = p["id"]
        plant_alerts = list_recent_alerts(plant_id, limit=recent_limit)
        for a in plant_alerts:
            sev = a.get("severity", "info")
            if sev not in severity_counts:
                severity_counts[sev] = 0
            severity_counts[sev] += 1
        all_alerts.extend(plant_alerts)

        plant_actions = list_recent_action_logs(plant_id, limit=recent_limit)
        all_actions.extend(plant_actions)

    all_alerts_sorted = sorted(all_alerts, key=lambda x: x.get("triggered_at", ""), reverse=True)
    all_actions_sorted = sorted(all_actions, key=lambda x: x.get("start_time", ""), reverse=True)

    recent_alerts = all_alerts_sorted[:recent_limit]
    recent_actions = all_actions_sorted[:recent_limit]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "devices": devices_with_latest,
            "plants": plants_rows,
            "severity_counts": severity_counts,
            "alerts": recent_alerts,
            "actions": recent_actions,
            "recent_limit": recent_limit,
        },
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
