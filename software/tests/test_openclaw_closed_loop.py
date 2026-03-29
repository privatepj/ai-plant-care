import time
import sqlite3
import pytest

from src.services.data_service import get_plant_by_id

"""
如何运行：
- 在 `software/` 目录下执行：`pytest -q`

失败定位：
- 测试会在断言错误信息里包含 `run_key/run_id`
- 同时附带当前从 SQLite 查询到的 `alerts` / `action_logs` 结果，便于你快速判断哪一步链路没走通
"""


def _db_select_one(sql: str, params: tuple):
    from src.db.sqlite_client import get_db_path

    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _db_select_all(sql: str, params: tuple):
    from src.db.sqlite_client import get_db_path

    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def _build_delta(profile: dict):
    humidity_delta = 5
    temp_delta = 3
    light_delta = max(100, int(profile["light_min_lux"] * 0.2))
    return humidity_delta, temp_delta, light_delta


def _build_telemetry_for_scenario(plant: dict, scenario: dict) -> dict:
    profile = plant["profile"]
    humidity_delta, temp_delta, light_delta = _build_delta(profile)

    # default: use optimal values to avoid unrelated alerts/actions
    payload = {
        "timestamp": int(scenario["timestamp"]),
        "soil_humidity": profile["soil_humidity_optimal"],
        "soil_temperature": profile["soil_temperature_optimal"],
        "air_temperature": profile["air_temperature_optimal"],
        "air_humidity": profile["air_humidity_optimal"],
        "light_lux": profile["light_optimal_lux"],
        "co2": 450.0,
        "tank_level": 80.0,
    }

    t = scenario["trigger"]
    if t == "soil_low":
        payload["soil_humidity"] = profile["soil_humidity_min"] - humidity_delta
    elif t == "air_high":
        payload["air_temperature"] = profile["air_temperature_max"] + temp_delta
    elif t == "light_low_air_high":
        payload["light_lux"] = profile["light_min_lux"] - light_delta
        payload["air_humidity"] = profile["air_humidity_max"] + humidity_delta
    else:
        raise ValueError(f"Unknown scenario trigger: {t}")

    return payload


@pytest.mark.parametrize(
    "scenario",
    [
        {
            "name": "A_soil_humidity_low",
            "plant_id": "plant_001",
            "trigger": "soil_low",
            "expected_alert_type": "soil_humidity_low",
            "expected_action_types": ["watering"],
        },
        {
            "name": "B_air_temperature_high",
            "plant_id": "plant_002",
            "trigger": "air_high",
            "expected_alert_type": "air_temperature_high",
            "expected_action_types": ["cooling"],
        },
        {
            "name": "C_light_low_and_air_humidity_high",
            "plant_id": "plant_003",
            "trigger": "light_low_air_high",
            "expected_alert_type": "light_low",
            "expected_action_types": ["lighting", "dehumidifying"],
        },
    ],
)
def test_openclaw_closed_loop(client, openclaw_token, scenario):
    plant = get_plant_by_id(scenario["plant_id"])
    assert plant is not None, f"Plant not found: {scenario['plant_id']}"
    device_id = plant["device_id"]

    # Keep each scenario unique to avoid sensor_data UNIQUE(device_id, timestamp) collisions.
    scenario_ts = int(time.time()) + (hash(scenario["name"]) % 1000)
    scenario_payload = {**scenario, "timestamp": scenario_ts}

    telemetry = _build_telemetry_for_scenario(plant, scenario_payload)
    run_key = f"telemetry-{device_id}-{scenario_ts}"

    resp = client.post(
        "/api/tasks/process-telemetry",
        headers={"x-openclaw-token": openclaw_token},
        json={
            "run_key": run_key,
            "device_id": device_id,
            "telemetry": telemetry,
            "trigger_source": "openclaw",
            "max_attempts": 3,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    run_id = body["task_run"]["run_id"]
    assert body["task_run"]["status"] == "success"

    print("\n[OpenClaw ClosedLoop Scenario]")
    print(f"name={scenario['name']}")
    print(f"plant_id={plant['id']} device_id={device_id}")
    print(f"run_key={run_key} run_id={run_id} status={body['task_run']['status']}")
    print("telemetry_keys=" + ",".join(sorted(telemetry.keys())))
    # 打印与告警/决策最相关的关键字段（避免日志过长）
    print(
        "telemetry_critical="
        f"soil_humidity={telemetry['soil_humidity']} "
        f"air_temperature={telemetry['air_temperature']} "
        f"air_humidity={telemetry['air_humidity']} "
        f"light_lux={telemetry['light_lux']}"
    )

    # 1) Call current growth data API
    growth_resp = client.get(f"/api/plants/{plant['id']}/growth?window_size=14")
    assert growth_resp.status_code == 200, growth_resp.text
    growth_json = growth_resp.json()
    assert "health_score" in growth_json
    assert "trend" in growth_json
    assert "growth_stage_result" in growth_json

    print(
        "growth_status=" + str(growth_json["health_score"]["status"])
    )

    # 2) Alerts assertion (pipeline -> alerts)
    alerts = _db_select_all(
        """
        SELECT * FROM alerts
        WHERE plant_id = ? AND alert_type = ?
        """,
        (plant["id"], scenario["expected_alert_type"]),
    )
    if not alerts:
        all_alerts = _db_select_all(
            "SELECT plant_id, alert_type, severity, triggered_at FROM alerts WHERE plant_id = ? ORDER BY id DESC LIMIT 20;",
            (plant["id"],),
        )
        raise AssertionError(
            f"[run_key={run_key} run_id={run_id}] Expected alert not found: {scenario['expected_alert_type']}. "
            f"Got alerts={all_alerts}"
        )

    print(
        "alerts_matched="
        + str(
            [
                {"alert_type": a["alert_type"], "severity": a["severity"], "triggered_at": a["triggered_at"]}
                for a in alerts
            ]
        )
    )

    # 3) Intervention operations assertion (pipeline -> action_logs)
    action_types = [a["action_type"] for a in _db_select_all(
        "SELECT action_type FROM action_logs WHERE plant_id = ?",
        (plant["id"],),
    )]
    for expected_action_type in scenario["expected_action_types"]:
        if expected_action_type not in action_types:
            all_actions = _db_select_all(
                "SELECT action_type, trigger_reason, start_time FROM action_logs WHERE plant_id = ? ORDER BY id DESC LIMIT 50;",
                (plant["id"],),
            )
            raise AssertionError(
                f"[run_key={run_key} run_id={run_id}] Expected action not found: {expected_action_type}. "
                f"Got action_types={action_types}, actions={all_actions}"
            )

    actions = _db_select_all(
        "SELECT action_type, trigger_reason, start_time FROM action_logs WHERE plant_id = ? ORDER BY id DESC LIMIT 20;",
        (plant["id"],),
    )
    print(
        "actions_matched="
        + str(
            [
                {"action_type": x["action_type"], "start_time": x["start_time"]}
                for x in actions
                if x["action_type"] in scenario["expected_action_types"]
            ]
        )
    )

