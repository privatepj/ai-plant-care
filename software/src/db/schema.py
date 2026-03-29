def create_tables(conn) -> None:
    # devices
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS devices (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT NOT NULL,
            last_seen TEXT NOT NULL
        );
        """
    )

    # plants
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS plants (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            species TEXT NOT NULL,
            stage TEXT NOT NULL,
            device_id TEXT,
            created_at TEXT NOT NULL,
            last_watered TEXT,

            soil_humidity_min REAL NOT NULL,
            soil_humidity_optimal REAL NOT NULL,
            soil_humidity_max REAL NOT NULL,
            soil_temperature_min REAL NOT NULL,
            soil_temperature_optimal REAL NOT NULL,
            soil_temperature_max REAL NOT NULL,
            air_temperature_min REAL NOT NULL,
            air_temperature_optimal REAL NOT NULL,
            air_temperature_max REAL NOT NULL,
            air_humidity_min REAL NOT NULL,
            air_humidity_optimal REAL NOT NULL,
            air_humidity_max REAL NOT NULL,
            light_min_lux REAL NOT NULL,
            light_optimal_lux REAL NOT NULL,
            light_max_lux REAL NOT NULL,

            FOREIGN KEY (device_id) REFERENCES devices(id)
        );
        """
    )

    conn.execute("CREATE INDEX IF NOT EXISTS idx_plants_device_id ON plants(device_id);")

    # sensor_data (telemetry history)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sensor_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            timestamp INTEGER NOT NULL,
            soil_humidity REAL NOT NULL,
            soil_temperature REAL NOT NULL,
            air_temperature REAL NOT NULL,
            air_humidity REAL NOT NULL,
            light_lux REAL NOT NULL,
            co2 REAL NOT NULL,
            tank_level REAL NOT NULL,
            received_at TEXT NOT NULL,

            FOREIGN KEY (device_id) REFERENCES devices(id)
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sensor_device_ts ON sensor_data(device_id, timestamp, id);")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_sensor_device_ts ON sensor_data(device_id, timestamp);")

    # growth_snapshots (growth analysis results)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS growth_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            window_start_ts INTEGER NOT NULL,
            window_end_ts INTEGER NOT NULL,
            snapshot_timestamp TEXT NOT NULL,

            overall_score REAL NOT NULL,
            health_status TEXT NOT NULL,

            soil_humidity_avg REAL NOT NULL,
            soil_humidity_change REAL NOT NULL,
            soil_temperature_avg REAL NOT NULL,
            soil_temperature_change REAL NOT NULL,
            air_temperature_avg REAL NOT NULL,
            air_temperature_change REAL NOT NULL,
            air_humidity_avg REAL NOT NULL,
            air_humidity_change REAL NOT NULL,
            light_lux_avg REAL NOT NULL,
            light_lux_change REAL NOT NULL,

            growth_stage_result TEXT NOT NULL,

            health_breakdown_json TEXT,
            trend_json TEXT
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_growth_plant_snapshot ON growth_snapshots(plant_id, snapshot_timestamp, id);")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_growth_plant_window ON growth_snapshots(plant_id, window_start_ts, window_end_ts);"
    )

    # alerts
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL,
            value REAL NOT NULL,
            threshold REAL NOT NULL,
            triggered_at TEXT NOT NULL,
            received_from TEXT
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_plant_time ON alerts(plant_id, triggered_at, id);")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_alert_dedup ON alerts(plant_id, device_id, alert_type, triggered_at);"
    )

    # action_logs
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS action_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            trigger_reason TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT,
            duration INTEGER,
            result TEXT
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_action_logs_plant_time ON action_logs(plant_id, start_time, id);")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_action_dedup ON action_logs(plant_id, device_id, action_type, trigger_reason, start_time);"
    )

    # task_runs (scheduler run status)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS task_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            job_name TEXT NOT NULL,
            run_key TEXT NOT NULL,
            status TEXT NOT NULL,
            attempt INTEGER NOT NULL DEFAULT 1,
            max_attempts INTEGER NOT NULL DEFAULT 1,
            trace_id TEXT NOT NULL,
            trigger_source TEXT NOT NULL,
            payload_json TEXT,
            result_json TEXT,
            error_message TEXT,
            next_retry_at TEXT,
            started_at TEXT NOT NULL,
            finished_at TEXT
        );
        """
    )
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_task_runs_run_id ON task_runs(run_id);")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_task_runs_run_key ON task_runs(run_key);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_task_runs_status_time ON task_runs(status, started_at);")

    # cooldown state for cross-process dedup
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cooldown_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id TEXT NOT NULL,
            cooldown_type TEXT NOT NULL,
            cooldown_key TEXT NOT NULL,
            last_triggered_at TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_cooldown_key ON cooldown_state(plant_id, cooldown_type, cooldown_key);"
    )

    conn.commit()

