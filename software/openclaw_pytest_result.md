# pytest 回归（OpenClaw 闭环测试）

## 运行命令
```bash
cd D:/cursorProject/python/ai-plant-care/software
./.venv/Scripts/python -m pytest -q -s
```

## 输出结果
```text
[OpenClaw ClosedLoop Scenario]
name=A_soil_humidity_low
plant_id=plant_001 device_id=device_001
run_key=telemetry-device_001-1774519962 run_id=9ce709c7-e355-4e77-b05f-fc632ff606b1 status=success
telemetry_keys=air_humidity,air_temperature,co2,light_lux,soil_humidity,soil_temperature,tank_level,timestamp
telemetry_critical=soil_humidity=45.0 air_temperature=25.0 air_humidity=70.0 light_lux=8000.0
growth_status=excellent
alerts_matched=[{'alert_type': 'soil_humidity_low', 'severity': 'warning', 'triggered_at': '2026-03-26T09:58:19.489300+00:00'}]
actions_matched=[{'action_type': 'watering', 'start_time': '2026-03-26T09:58:19.504093+00:00'}]
.
[OpenClaw ClosedLoop Scenario]
name=B_air_temperature_high
plant_id=plant_002 device_id=device_002
run_key=telemetry-device_002-1774519214 run_id=9a203695-a54f-4925-b554-aad73d1f488e status=success
telemetry_keys=air_humidity,air_temperature,co2,light_lux,soil_humidity,soil_temperature,tank_level,timestamp
telemetry_critical=soil_humidity=55.0 air_temperature=33.0 air_humidity=65.0 light_lux=10000.0
growth_status=excellent
alerts_matched=[{'alert_type': 'air_temperature_high', 'severity': 'warning', 'triggered_at': '2026-03-26T09:58:19.613245+00:00'}]
actions_matched=[{'action_type': 'cooling', 'start_time': '2026-03-26T09:58:19.630431+00:00'}]
.
[OpenClaw ClosedLoop Scenario]
name=C_light_low_and_air_humidity_high
plant_id=plant_003 device_id=device_003
run_key=telemetry-device_003-1774519821 run_id=144f28a2-a856-432d-bedf-a14d2a881936 status=success
telemetry_keys=air_humidity,air_temperature,co2,light_lux,soil_humidity,soil_temperature,tank_level,timestamp
telemetry_critical=soil_humidity=30.0 air_temperature=20.0 air_humidity=75.0 light_lux=4000.0
growth_status=excellent
alerts_matched=[{'alert_type': 'light_low', 'severity': 'info', 'triggered_at': '2026-03-26T09:58:19.717648+00:00'}]
actions_matched=[{'action_type': 'dehumidifying', 'start_time': '2026-03-26T09:58:19.734350+00:00'}, {'action_type': 'lighting', 'start_time': '2026-03-26T09:58:19.734350+00:00'}]
.
============================== warnings summary ===============================
tests/test_openclaw_closed_loop.py::test_openclaw_closed_loop[scenario0]
  D:\cursorProject\python\ai-plant-care\software\.venv\lib\site-packages\httpx\_client.py:680: DeprecationWarning: The 'app' shortcut is now deprecated. Use the explicit style 'transport=WSGITransport(app=...)' instead.
    warnings.warn(message, DeprecationWarning)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 passed, 1 warning in 1.99s
```

## 结论
- 测试通过：`3 passed`
- 警告：`1 warning`（`httpx/_client.py` 的 DeprecationWarning，不影响断言结果）
