"""
test_openclaw_closed_loop_cli.py

OpenClaw CLI Skill 闭环测试。
直接调用 task_runner.run_task，不走 HTTP，覆盖 3 个场景：
  A: soil_humidity_low    → watering
  B: air_temperature_high → cooling
  C: light_low + air_humidity_high → lighting + dehumidifying

如何运行：
    cd software
    pytest tests/test_openclaw_closed_loop_cli.py -v -s
"""

import sqlite3
import time
import uuid

import pytest

from services.task_runner import run_task
from services.data_service import get_plant_by_id


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _db_select_all(sql: str, params: tuple):
    from db.sqlite_client import get_db_path

    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def _build_telemetry(plant: dict, trigger: str, timestamp: int) -> dict:
    profile = plant["profile"]
    humidity_delta = 5
    temp_delta = 3
    light_delta = max(100, int(profile["light_min_lux"] * 0.2))

    payload = {
        "timestamp": timestamp,
        "soil_humidity": float(profile["soil_humidity_optimal"]),
        "soil_temperature": float(profile["soil_temperature_optimal"]),
        "air_temperature": float(profile["air_temperature_optimal"]),
        "air_humidity": float(profile["air_humidity_optimal"]),
        "light_lux": float(profile["light_optimal_lux"]),
        "co2": 450.0,
        "tank_level": 80.0,
    }

    if trigger == "soil_low":
        payload["soil_humidity"] = float(profile["soil_humidity_min"] - humidity_delta)
    elif trigger == "air_high":
        payload["air_temperature"] = float(profile["air_temperature_max"] + temp_delta)
    elif trigger == "light_low_air_high":
        payload["light_lux"] = float(profile["light_min_lux"] - light_delta)
        payload["air_humidity"] = float(profile["air_humidity_max"] + humidity_delta)
    else:
        raise ValueError(f"Unknown trigger: {trigger}")

    return payload


# ---------------------------------------------------------------------------
# parametrized test
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "scenario",
    [
        {
            "name": "CLI_A_soil_humidity_low",
            "plant_id": "plant_001",
            "trigger": "soil_low",
            "expected_alert_type": "soil_humidity_low",
            "expected_action_types": ["watering"],
        },
        {
            "name": "CLI_B_air_temperature_high",
            "plant_id": "plant_002",
            "trigger": "air_high",
            "expected_alert_type": "air_temperature_high",
            "expected_action_types": ["cooling"],
        },
        {
            "name": "CLI_C_light_low_and_air_humidity_high",
            "plant_id": "plant_003",
            "trigger": "light_low_air_high",
            "expected_alert_type": "light_low",
            "expected_action_types": ["lighting", "dehumidifying"],
        },
    ],
)
def test_cli_closed_loop(scenario):
    plant = get_plant_by_id(scenario["plant_id"])
    assert plant is not None, f"Plant not found: {scenario['plant_id']}"
    device_id = plant["device_id"]

    ts = int(time.time()) + (hash(scenario["name"]) % 1000)
    run_key = f"cli-telemetry-{device_id}-{ts}-{uuid.uuid4().hex[:8]}"
    telemetry = _build_telemetry(plant, scenario["trigger"], ts)

    # ---- 直接调用 task_runner（不走 HTTP）----
    result = run_task(
        job_name="process_telemetry",
        run_key=run_key,
        payload={"device_id": device_id, "telemetry": telemetry},
        trigger_source="openclaw_cli_test",
        max_attempts=3,
    )

    print(f"\n[CLI ClosedLoop] name={scenario['name']}")
    print(f"  plant_id={plant['id']} device_id={device_id}")
    print(f"  run_key={run_key} status={result['task_run']['status']}")
    print(
        f"  telemetry: soil_humidity={telemetry['soil_humidity']} "
        f"air_temperature={telemetry['air_temperature']} "
        f"air_humidity={telemetry['air_humidity']} "
        f"light_lux={telemetry['light_lux']}"
    )

    assert result["status"] == "success", f"run_task failed: {result}"
    assert result["task_run"]["status"] == "success", f"task_run not success: {result['task_run']}"
    task_run_result = result.get("result", {})
    print(
        f"  snapshot_count={task_run_result.get('snapshot_count')} "
        f"alert_count={task_run_result.get('alert_count')} "
        f"action_count={task_run_result.get('action_count')}"
    )

    # ---- 告警验证 ----
    alerts = _db_select_all(
        "SELECT * FROM alerts WHERE plant_id = ? AND alert_type = ?",
        (plant["id"], scenario["expected_alert_type"]),
    )
    if not alerts:
        all_alerts = _db_select_all(
            "SELECT plant_id, alert_type, severity FROM alerts WHERE plant_id = ? ORDER BY id DESC LIMIT 20",
            (plant["id"],),
        )
        raise AssertionError(
            f"Expected alert '{scenario['expected_alert_type']}' not found. "
            f"Got alerts={all_alerts}"
        )
    print(f"  alerts_matched={[{'alert_type': a['alert_type'], 'severity': a['severity']} for a in alerts]}")

    # ---- 决策动作验证 ----
    action_types = [r["action_type"] for r in _db_select_all(
        "SELECT action_type FROM action_logs WHERE plant_id = ?",
        (plant["id"],),
    )]
    for expected in scenario["expected_action_types"]:
        if expected not in action_types:
            all_actions = _db_select_all(
                "SELECT action_type FROM action_logs WHERE plant_id = ? ORDER BY id DESC LIMIT 20",
                (plant["id"],),
            )
            raise AssertionError(
                f"Expected action '{expected}' not found. "
                f"Got action_types={action_types}, all_actions={all_actions}"
            )
    matched = [a for a in action_types if a in scenario["expected_action_types"]]
    print(f"  actions_matched={matched}")

    # ---- 幂等性验证：同 run_key 重复调用不重复执行 ----
    result2 = run_task(
        job_name="process_telemetry",
        run_key=run_key,
        payload={"device_id": device_id, "telemetry": telemetry},
        trigger_source="openclaw_cli_test",
        max_attempts=3,
    )
    assert result2["status"] == "success"
    assert result2["idempotent"] is True, "Second call with same run_key should be idempotent"
    print(f"  idempotent_check=pass (second call returned idempotent=True)")
