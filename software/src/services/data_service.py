import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from db.schema import create_tables
from db.sqlite_client import get_connection


# Seed (用于首次初始化，保证演示可运行)
SEED_PLANTS = [
    {
        "id": "plant_001",
        "name": "绿萝",
        "species": "Epipremnum_aureum",
        "profile": {
            "soil_humidity_min": 50,
            "soil_humidity_optimal": 60,
            "soil_humidity_max": 80,
            "soil_temperature_min": 15,
            "soil_temperature_optimal": 22,
            "soil_temperature_max": 30,
            "air_temperature_min": 18,
            "air_temperature_optimal": 25,
            "air_temperature_max": 28,
            "air_humidity_min": 60,
            "air_humidity_optimal": 70,
            "air_humidity_max": 80,
            "light_min_lux": 1000,
            "light_optimal_lux": 8000,
            "light_max_lux": 25000,
        },
        "stage": "growth",
        "device_id": "device_001",
        "created_at": "2026-03-01T10:00:00Z",
        "last_watered": "2026-03-20T10:30:00Z",
    },
    {
        "id": "plant_002",
        "name": "吊兰",
        "species": "Chlorophytum_comosum",
        "profile": {
            "soil_humidity_min": 40,
            "soil_humidity_optimal": 55,
            "soil_humidity_max": 70,
            "soil_temperature_min": 12,
            "soil_temperature_optimal": 20,
            "soil_temperature_max": 28,
            "air_temperature_min": 15,
            "air_temperature_optimal": 22,
            "air_temperature_max": 30,
            "air_humidity_min": 50,
            "air_humidity_optimal": 65,
            "air_humidity_max": 85,
            "light_min_lux": 2000,
            "light_optimal_lux": 10000,
            "light_max_lux": 30000,
        },
        "stage": "growth",
        "device_id": "device_002",
        "created_at": "2026-03-05T10:00:00Z",
        "last_watered": "2026-03-21T14:00:00Z",
    },
    {
        "id": "plant_003",
        "name": "多肉",
        "species": "Succulent",
        "profile": {
            "soil_humidity_min": 20,
            "soil_humidity_optimal": 30,
            "soil_humidity_max": 50,
            "soil_temperature_min": 10,
            "soil_temperature_optimal": 20,
            "soil_temperature_max": 35,
            "air_temperature_min": 10,
            "air_temperature_optimal": 20,
            "air_temperature_max": 35,
            "air_humidity_min": 30,
            "air_humidity_optimal": 50,
            "air_humidity_max": 70,
            "light_min_lux": 5000,
            "light_optimal_lux": 15000,
            "light_max_lux": 40000,
        },
        "stage": "dormant",
        "device_id": "device_003",
        "created_at": "2026-03-10T10:00:00Z",
        "last_watered": "2026-03-15T09:00:00Z",
    },
]

SEED_SENSORS = [
    {
        "device_id": "device_001",
        "timestamp": 1700000000,
        "soil_humidity": 45,
        "soil_temperature": 22,
        "air_temperature": 23,
        "air_humidity": 65,
        "light_lux": 5000,
        "co2": 450,
        "tank_level": 80,
    },
    {
        "device_id": "device_002",
        "timestamp": 1700000000,
        "soil_humidity": 38,
        "soil_temperature": 18,
        "air_temperature": 20,
        "air_humidity": 55,
        "light_lux": 8000,
        "co2": 500,
        "tank_level": 70,
    },
    {
        "device_id": "device_003",
        "timestamp": 1700000000,
        "soil_humidity": 25,
        "soil_temperature": 20,
        "air_temperature": 22,
        "air_humidity": 45,
        "light_lux": 15000,
        "co2": 400,
        "tank_level": 90,
    },
]

SEED_DEVICES = [
    {
        "id": "device_001",
        "name": "绿萝监测仪",
        "location": "客厅",
        "status": "online",
        "last_seen": "2026-03-24T15:00:00Z",
    },
    {
        "id": "device_002",
        "name": "吊兰监测仪",
        "location": "卧室",
        "status": "online",
        "last_seen": "2026-03-24T15:00:00Z",
    },
    {
        "id": "device_003",
        "name": "多肉监测仪",
        "location": "阳台",
        "status": "online",
        "last_seen": "2026-03-24T15:00:00Z",
    },
]


def _row_to_device(row: Any) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "location": row["location"],
        "status": row["status"],
        "last_seen": row["last_seen"],
    }


def _row_to_plant(row: Any) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "species": row["species"],
        "stage": row["stage"],
        "device_id": row["device_id"],
        "created_at": row["created_at"],
        "last_watered": row["last_watered"],
        "profile": {
            "soil_humidity_min": row["soil_humidity_min"],
            "soil_humidity_optimal": row["soil_humidity_optimal"],
            "soil_humidity_max": row["soil_humidity_max"],
            "soil_temperature_min": row["soil_temperature_min"],
            "soil_temperature_optimal": row["soil_temperature_optimal"],
            "soil_temperature_max": row["soil_temperature_max"],
            "air_temperature_min": row["air_temperature_min"],
            "air_temperature_optimal": row["air_temperature_optimal"],
            "air_temperature_max": row["air_temperature_max"],
            "air_humidity_min": row["air_humidity_min"],
            "air_humidity_optimal": row["air_humidity_optimal"],
            "air_humidity_max": row["air_humidity_max"],
            "light_min_lux": row["light_min_lux"],
            "light_optimal_lux": row["light_optimal_lux"],
            "light_max_lux": row["light_max_lux"],
        },
    }


def _row_to_sensor(row: Any) -> Dict[str, Any]:
    return {
        "device_id": row["device_id"],
        "timestamp": row["timestamp"],
        "soil_humidity": row["soil_humidity"],
        "soil_temperature": row["soil_temperature"],
        "air_temperature": row["air_temperature"],
        "air_humidity": row["air_humidity"],
        "light_lux": row["light_lux"],
        "co2": row["co2"],
        "tank_level": row["tank_level"],
    }


def _ensure_db_initialized() -> None:
    conn = get_connection()
    try:
        create_tables(conn)

        device_count = conn.execute("SELECT COUNT(*) AS c FROM devices;").fetchone()["c"]
        if device_count == 0:
            conn.executemany(
                """
                INSERT INTO devices (id, name, location, status, last_seen)
                VALUES (:id, :name, :location, :status, :last_seen);
                """,
                SEED_DEVICES,
            )

            plant_rows = []
            for p in SEED_PLANTS:
                prof = p["profile"]
                plant_rows.append(
                    {
                        "id": p["id"],
                        "name": p["name"],
                        "species": p["species"],
                        "stage": p["stage"],
                        "device_id": p["device_id"],
                        "created_at": p["created_at"],
                        "last_watered": p["last_watered"],
                        "soil_humidity_min": prof["soil_humidity_min"],
                        "soil_humidity_optimal": prof["soil_humidity_optimal"],
                        "soil_humidity_max": prof["soil_humidity_max"],
                        "soil_temperature_min": prof["soil_temperature_min"],
                        "soil_temperature_optimal": prof["soil_temperature_optimal"],
                        "soil_temperature_max": prof["soil_temperature_max"],
                        "air_temperature_min": prof["air_temperature_min"],
                        "air_temperature_optimal": prof["air_temperature_optimal"],
                        "air_temperature_max": prof["air_temperature_max"],
                        "air_humidity_min": prof["air_humidity_min"],
                        "air_humidity_optimal": prof["air_humidity_optimal"],
                        "air_humidity_max": prof["air_humidity_max"],
                        "light_min_lux": prof["light_min_lux"],
                        "light_optimal_lux": prof["light_optimal_lux"],
                        "light_max_lux": prof["light_max_lux"],
                    }
                )

            conn.executemany(
                """
                INSERT INTO plants (
                    id, name, species, stage, device_id, created_at, last_watered,
                    soil_humidity_min, soil_humidity_optimal, soil_humidity_max,
                    soil_temperature_min, soil_temperature_optimal, soil_temperature_max,
                    air_temperature_min, air_temperature_optimal, air_temperature_max,
                    air_humidity_min, air_humidity_optimal, air_humidity_max,
                    light_min_lux, light_optimal_lux, light_max_lux
                )
                VALUES (
                    :id, :name, :species, :stage, :device_id, :created_at, :last_watered,
                    :soil_humidity_min, :soil_humidity_optimal, :soil_humidity_max,
                    :soil_temperature_min, :soil_temperature_optimal, :soil_temperature_max,
                    :air_temperature_min, :air_temperature_optimal, :air_temperature_max,
                    :air_humidity_min, :air_humidity_optimal, :air_humidity_max,
                    :light_min_lux, :light_optimal_lux, :light_max_lux
                );
                """,
                plant_rows,
            )

            received_at = datetime.utcnow().isoformat()
            conn.executemany(
                """
                INSERT INTO sensor_data (
                    device_id, timestamp, soil_humidity, soil_temperature,
                    air_temperature, air_humidity, light_lux, co2, tank_level, received_at
                )
                VALUES (
                    :device_id, :timestamp, :soil_humidity, :soil_temperature,
                    :air_temperature, :air_humidity, :light_lux, :co2, :tank_level, :received_at
                );
                """,
                [{**s, "received_at": received_at} for s in SEED_SENSORS],
            )

            conn.commit()
    finally:
        conn.close()


_ensure_db_initialized()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_plants() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM plants ORDER BY created_at;").fetchall()
        return [_row_to_plant(r) for r in rows]
    finally:
        conn.close()


def get_devices() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM devices ORDER BY id;").fetchall()
        return [_row_to_device(r) for r in rows]
    finally:
        conn.close()


def get_plants_by_device(device_id: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM plants WHERE device_id = ? ORDER BY created_at;", (device_id,)).fetchall()
        return [_row_to_plant(r) for r in rows]
    finally:
        conn.close()


def get_plant_by_id(plant_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM plants WHERE id = ?;", (plant_id,)).fetchone()
        return _row_to_plant(row) if row else None
    finally:
        conn.close()


def get_sensor_by_device(device_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT * FROM sensor_data
            WHERE device_id = ?
            ORDER BY timestamp DESC, id DESC
            LIMIT 1;
            """,
            (device_id,),
        ).fetchone()
        return _row_to_sensor(row) if row else None
    finally:
        conn.close()


def list_sensor_history_by_device(device_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM sensor_data
            WHERE device_id = ?
            ORDER BY timestamp DESC, id DESC
            LIMIT ?;
            """,
            (device_id, limit),
        ).fetchall()
        # Reverse to keep (earliest -> latest) order for analysis.
        rows = list(reversed(rows))
        return [_row_to_sensor(r) for r in rows]
    finally:
        conn.close()


def insert_sensor_data(device_id: str, sensor_payload: Dict[str, Any]) -> int:
    """
    Insert a new telemetry row.
    sensor_payload should match SensorData minus device_id.
    """
    conn = get_connection()
    try:
        received_at = utc_now_iso()
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO sensor_data (
                device_id, timestamp, soil_humidity, soil_temperature,
                air_temperature, air_humidity, light_lux, co2, tank_level, received_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                device_id,
                sensor_payload["timestamp"],
                sensor_payload["soil_humidity"],
                sensor_payload["soil_temperature"],
                sensor_payload["air_temperature"],
                sensor_payload["air_humidity"],
                sensor_payload["light_lux"],
                sensor_payload["co2"],
                sensor_payload["tank_level"],
                received_at,
            ),
        )
        conn.commit()
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = conn.execute(
            "SELECT id FROM sensor_data WHERE device_id = ? AND timestamp = ? LIMIT 1;",
            (device_id, sensor_payload["timestamp"]),
        ).fetchone()
        return int(row["id"]) if row else 0
    finally:
        conn.close()


def bind_plant_to_device(plant_id: str, device_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        conn.execute("UPDATE plants SET device_id = ? WHERE id = ?;", (device_id, plant_id))
        conn.commit()
        return get_plant_by_id(plant_id)
    finally:
        conn.close()


def insert_growth_snapshot(plant_id: str, device_id: str, window_start_ts: int, window_end_ts: int, snapshot: Dict[str, Any]) -> int:
    conn = get_connection()
    try:
        health = snapshot["health_score"]
        trend = snapshot["trend"]
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO growth_snapshots (
                plant_id, device_id, window_start_ts, window_end_ts, snapshot_timestamp,
                overall_score, health_status,
                soil_humidity_avg, soil_humidity_change,
                soil_temperature_avg, soil_temperature_change,
                air_temperature_avg, air_temperature_change,
                air_humidity_avg, air_humidity_change,
                light_lux_avg, light_lux_change,
                growth_stage_result,
                health_breakdown_json, trend_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                plant_id,
                device_id,
                window_start_ts,
                window_end_ts,
                utc_now_iso(),
                health["overall_score"],
                health["status"],
                trend["soil_humidity_avg"],
                trend["soil_humidity_change"],
                trend["soil_temperature_avg"],
                trend["soil_temperature_change"],
                trend["air_temperature_avg"],
                trend["air_temperature_change"],
                trend["air_humidity_avg"],
                trend["air_humidity_change"],
                trend["light_lux_avg"],
                trend["light_lux_change"],
                snapshot["growth_stage_result"],
                json.dumps({k: v for k, v in health.items() if k not in ("overall_score", "status")}, ensure_ascii=False),
                json.dumps(trend, ensure_ascii=False),
            ),
        )
        conn.commit()
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = conn.execute(
            """
            SELECT id FROM growth_snapshots
            WHERE plant_id = ? AND window_start_ts = ? AND window_end_ts = ?
            LIMIT 1;
            """,
            (plant_id, window_start_ts, window_end_ts),
        ).fetchone()
        return int(row["id"]) if row else 0
    finally:
        conn.close()


def _row_to_growth_snapshot(row: Any) -> Dict[str, Any]:
    trend = {
        "soil_humidity_avg": row["soil_humidity_avg"],
        "soil_humidity_change": row["soil_humidity_change"],
        "soil_temperature_avg": row["soil_temperature_avg"],
        "soil_temperature_change": row["soil_temperature_change"],
        "air_temperature_avg": row["air_temperature_avg"],
        "air_temperature_change": row["air_temperature_change"],
        "air_humidity_avg": row["air_humidity_avg"],
        "air_humidity_change": row["air_humidity_change"],
        "light_lux_avg": row["light_lux_avg"],
        "light_lux_change": row["light_lux_change"],
    }
    return {
        "plant_id": row["plant_id"],
        "device_id": row["device_id"],
        "window_start_ts": row["window_start_ts"],
        "window_end_ts": row["window_end_ts"],
        "snapshot_timestamp": row["snapshot_timestamp"],
        "health_score": {
            "overall_score": row["overall_score"],
            "status": row["health_status"],
        },
        "trend": trend,
        "growth_stage_result": row["growth_stage_result"],
        "health_breakdown_json": row["health_breakdown_json"],
        "trend_json": row["trend_json"],
    }


def get_latest_growth_snapshot(plant_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT * FROM growth_snapshots
            WHERE plant_id = ?
            ORDER BY snapshot_timestamp DESC, id DESC
            LIMIT 1;
            """,
            (plant_id,),
        ).fetchone()
        return _row_to_growth_snapshot(row) if row else None
    finally:
        conn.close()


def list_growth_snapshots(plant_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM growth_snapshots
            WHERE plant_id = ?
            ORDER BY snapshot_timestamp DESC, id DESC
            LIMIT ?;
            """,
            (plant_id, limit),
        ).fetchall()
        return [_row_to_growth_snapshot(r) for r in rows]
    finally:
        conn.close()


def insert_alert(plant_id: str, device_id: str, alert_payload: Dict[str, Any]) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO alerts (
                plant_id, device_id, alert_type, severity, message, value, threshold, triggered_at, received_from
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                plant_id,
                device_id,
                alert_payload["alert_type"],
                alert_payload["severity"],
                alert_payload["message"],
                float(alert_payload["value"]),
                float(alert_payload["threshold"]),
                alert_payload["triggered_at"],
                alert_payload.get("received_from"),
            ),
        )
        conn.commit()
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = conn.execute(
            """
            SELECT id FROM alerts
            WHERE plant_id = ? AND device_id = ? AND alert_type = ? AND triggered_at = ?
            LIMIT 1;
            """,
            (plant_id, device_id, alert_payload["alert_type"], alert_payload["triggered_at"]),
        ).fetchone()
        return int(row["id"]) if row else 0
    finally:
        conn.close()


def list_recent_alerts(plant_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM alerts
            WHERE plant_id = ?
            ORDER BY triggered_at DESC, id DESC
            LIMIT ?;
            """,
            (plant_id, limit),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "plant_id": r["plant_id"],
                "device_id": r["device_id"],
                "alert_type": r["alert_type"],
                "severity": r["severity"],
                "message": r["message"],
                "value": r["value"],
                "threshold": r["threshold"],
                "triggered_at": r["triggered_at"],
                "resolved_at": None,
            }
            for r in rows
        ]
    finally:
        conn.close()


def insert_action_log(plant_id: str, device_id: str, action_payload: Dict[str, Any]) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO action_logs (
                plant_id, device_id, action_type, trigger_reason, start_time, end_time, duration, result
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                plant_id,
                device_id,
                action_payload["action_type"],
                action_payload["trigger_reason"],
                action_payload["start_time"],
                action_payload.get("end_time"),
                action_payload.get("duration"),
                action_payload.get("result"),
            ),
        )
        conn.commit()
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = conn.execute(
            """
            SELECT id FROM action_logs
            WHERE plant_id = ? AND device_id = ? AND action_type = ? AND trigger_reason = ? AND start_time = ?
            LIMIT 1;
            """,
            (
                plant_id,
                device_id,
                action_payload["action_type"],
                action_payload["trigger_reason"],
                action_payload["start_time"],
            ),
        ).fetchone()
        return int(row["id"]) if row else 0
    finally:
        conn.close()


def list_recent_action_logs(plant_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM action_logs
            WHERE plant_id = ?
            ORDER BY start_time DESC, id DESC
            LIMIT ?;
            """,
            (plant_id, limit),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "plant_id": r["plant_id"],
                "device_id": r["device_id"],
                "action_type": r["action_type"],
                "trigger_reason": r["trigger_reason"],
                "start_time": r["start_time"],
                "end_time": r["end_time"],
                "duration": r["duration"],
                "result": r["result"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def create_task_run(
    run_id: str,
    job_name: str,
    run_key: str,
    trace_id: str,
    trigger_source: str,
    payload: Dict[str, Any],
    max_attempts: int,
) -> Dict[str, Any]:
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM task_runs WHERE run_key = ? LIMIT 1;", (run_key,)).fetchone()
        if existing:
            return _row_to_task_run(existing)
        started_at = utc_now_iso()
        conn.execute(
            """
            INSERT INTO task_runs (
                run_id, job_name, run_key, status, attempt, max_attempts,
                trace_id, trigger_source, payload_json, started_at
            ) VALUES (?, ?, ?, 'running', 1, ?, ?, ?, ?, ?);
            """,
            (run_id, job_name, run_key, max_attempts, trace_id, trigger_source, json.dumps(payload, ensure_ascii=False), started_at),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM task_runs WHERE run_id = ? LIMIT 1;", (run_id,)).fetchone()
        return _row_to_task_run(row)
    finally:
        conn.close()


def get_task_run_by_key(run_key: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM task_runs WHERE run_key = ? LIMIT 1;", (run_key,)).fetchone()
        return _row_to_task_run(row) if row else None
    finally:
        conn.close()


def get_task_run_by_id(run_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM task_runs WHERE run_id = ? LIMIT 1;", (run_id,)).fetchone()
        return _row_to_task_run(row) if row else None
    finally:
        conn.close()


def mark_task_run_success(run_id: str, result: Dict[str, Any]) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE task_runs
            SET status = 'success', result_json = ?, finished_at = ?, error_message = NULL, next_retry_at = NULL
            WHERE run_id = ?;
            """,
            (json.dumps(result, ensure_ascii=False), utc_now_iso(), run_id),
        )
        conn.commit()
    finally:
        conn.close()


def mark_task_run_failed(run_id: str, error_message: str, retry_delay_seconds: Optional[int] = None) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM task_runs WHERE run_id = ? LIMIT 1;", (run_id,)).fetchone()
        if not row:
            return {}
        attempt = int(row["attempt"])
        max_attempts = int(row["max_attempts"])
        now_iso = utc_now_iso()
        if attempt < max_attempts and retry_delay_seconds:
            next_retry_at = (datetime.now(timezone.utc) + timedelta(seconds=retry_delay_seconds)).isoformat()
            conn.execute(
                """
                UPDATE task_runs
                SET status = 'retrying', error_message = ?, attempt = ?, next_retry_at = ?, finished_at = ?
                WHERE run_id = ?;
                """,
                (error_message, attempt + 1, next_retry_at, now_iso, run_id),
            )
        else:
            conn.execute(
                """
                UPDATE task_runs
                SET status = 'failed', error_message = ?, finished_at = ?, next_retry_at = NULL
                WHERE run_id = ?;
                """,
                (error_message, now_iso, run_id),
            )
        conn.commit()
        updated = conn.execute("SELECT * FROM task_runs WHERE run_id = ? LIMIT 1;", (run_id,)).fetchone()
        return _row_to_task_run(updated) if updated else {}
    finally:
        conn.close()


def upsert_cooldown(plant_id: str, cooldown_type: str, cooldown_key: str) -> None:
    conn = get_connection()
    try:
        now_iso = utc_now_iso()
        conn.execute(
            """
            INSERT INTO cooldown_state (plant_id, cooldown_type, cooldown_key, last_triggered_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(plant_id, cooldown_type, cooldown_key)
            DO UPDATE SET last_triggered_at = excluded.last_triggered_at;
            """,
            (plant_id, cooldown_type, cooldown_key, now_iso),
        )
        conn.commit()
    finally:
        conn.close()


def is_in_cooldown(plant_id: str, cooldown_type: str, cooldown_key: str, cooldown_seconds: int) -> bool:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT last_triggered_at FROM cooldown_state
            WHERE plant_id = ? AND cooldown_type = ? AND cooldown_key = ?
            LIMIT 1;
            """,
            (plant_id, cooldown_type, cooldown_key),
        ).fetchone()
        if not row:
            return False
        last_ts = datetime.fromisoformat(row["last_triggered_at"])
        return (datetime.now(timezone.utc) - last_ts).total_seconds() < cooldown_seconds
    finally:
        conn.close()


def _row_to_task_run(row: Any) -> Dict[str, Any]:
    return {
        "run_id": row["run_id"],
        "job_name": row["job_name"],
        "run_key": row["run_key"],
        "status": row["status"],
        "attempt": row["attempt"],
        "max_attempts": row["max_attempts"],
        "trace_id": row["trace_id"],
        "trigger_source": row["trigger_source"],
        "payload_json": row["payload_json"],
        "result_json": row["result_json"],
        "error_message": row["error_message"],
        "next_retry_at": row["next_retry_at"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }

