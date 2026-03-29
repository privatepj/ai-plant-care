# OpenClaw CLI Skill 调用示例

> 本文件替代原 `examples-http-requests.md`。
> 所有"执行类"操作已改为 CLI Job 脚本，OpenClaw 通过 **ExecuteCommand** 直接调用，不再依赖 HTTP 服务常驻。

---

## 前置条件

```bash
# 激活虚拟环境
cd /path/to/ai-plant-care/software
source .venv/bin/activate   # Linux/macOS
# .\.venv\Scripts\activate  # Windows PowerShell

# 设置可选环境变量（不设置也能运行，使用默认值）
export ALERT_COOLDOWN_SECONDS=600
export DECISION_COOLDOWN_SECONDS=600
export TASK_MAX_ATTEMPTS=3
```

---

## 1. 处理传感器遥测 `process_telemetry.py`

**触发时机**：设备上报遥测后，OpenClaw 定时每 15 分钟调度一次。

```bash
python -m src.jobs.process_telemetry --input-json '{
  "run_key": "telemetry-device_001-1711440000",
  "device_id": "device_001",
  "trigger_source": "openclaw",
  "max_attempts": 3,
  "telemetry": {
    "timestamp": 1711440000,
    "soil_humidity": 35.0,
    "soil_temperature": 22.5,
    "air_temperature": 28.5,
    "air_humidity": 55.0,
    "light_lux": 800.0,
    "co2": 450.0,
    "tank_level": 75.0
  }
}'
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "idempotent": false,
  "task_run": {
    "run_id": "a1b2c3d4-...",
    "job_name": "process_telemetry",
    "status": "success",
    "started_at": "2026-03-26T10:00:00+00:00",
    "finished_at": "2026-03-26T10:00:01+00:00"
  },
  "result": {
    "ok": true,
    "snapshot_count": 1,
    "alert_count": 2,
    "action_count": 1,
    "processed_at": "2026-03-26T10:00:01+00:00"
  }
}
```

**幂等重复调用（同 run_key）**：

```json
{
  "status": "success",
  "idempotent": true,
  "task_run": { "run_id": "a1b2c3d4-...", "status": "success", "..." }
}
```

---

## 2. 生成植物心情上下文 `generate_mood_context.py`

**触发时机**：每天早 8 点，生成当日心情分析上下文供 LLM 使用。

```bash
python -m src.jobs.generate_mood_context --input-json '{
  "run_key": "mood-plant_001-20260326",
  "plant_id": "plant_001",
  "window": "7d",
  "trigger_source": "openclaw"
}'
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "idempotent": false,
  "task_run": { "status": "success", "..." },
  "result": {
    "plant_id": "plant_001",
    "plant_name": "绿萝",
    "generated_at": "2026-03-26T00:00:01+00:00",
    "context": {
      "analysis": { "health_score": { "score": 72, "status": "fair" }, "trend": "stable" },
      "active_alerts": [ { "alert_type": "soil_humidity_low", "severity": "warning" } ],
      "recommended_action": "watering"
    },
    "mood_prompt": "你是园艺助理...",
    "for_openclaw": { "input_json": { "health_status": "fair", "recommended_action": "watering" } }
  }
}
```

---

## 3. 查询生长快照 `get_growth.py`

```bash
python -m src.jobs.get_growth --plant-id plant_001
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "plant_id": "plant_001",
  "snapshot": {
    "id": 42,
    "plant_id": "plant_001",
    "health_score": { "score": 80, "status": "good" },
    "trend": "improving",
    "growth_stage_result": "growth",
    "created_at": "2026-03-26T09:58:00+00:00"
  }
}
```

---

## 4. 查询告警列表 `get_alerts.py`

```bash
python -m src.jobs.get_alerts --plant-id plant_001 --limit 5
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "plant_id": "plant_001",
  "total": 2,
  "alerts": [
    { "id": 15, "alert_type": "soil_humidity_low", "severity": "warning", "triggered_at": "2026-03-26T09:58:00+00:00" },
    { "id": 14, "alert_type": "air_temperature_high", "severity": "warning", "triggered_at": "2026-03-26T09:43:00+00:00" }
  ]
}
```

---

## 5. 查询最新传感器 `get_latest_sensor.py`

```bash
python -m src.jobs.get_latest_sensor --device-id device_001
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "device_id": "device_001",
  "sensor": {
    "device_id": "device_001",
    "timestamp": 1711440000,
    "soil_humidity": 35.0,
    "soil_temperature": 22.5,
    "air_temperature": 28.5,
    "air_humidity": 55.0,
    "light_lux": 800.0,
    "co2": 450.0,
    "tank_level": 75.0
  }
}
```

---

## 6. 重放失败任务 `retry_task.py`

```bash
python -m src.jobs.retry_task --run-id a1b2c3d4-e5f6-7890-abcd-ef1234567890
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "idempotent": false,
  "task_run": { "run_id": "new-run-id-...", "status": "success" }
}
```

**不可重试（非 failed/retrying）**：

```json
{
  "status": "failed",
  "error": "Task status 'success' does not support retry"
}
```

---

## 7. 查询执行指标 `get_metrics.py`

```bash
python -m src.jobs.get_metrics
```

**成功响应（exit 0）**：

```json
{
  "status": "success",
  "generated_at": "2026-03-26T10:05:00+00:00",
  "in_process_metrics": {
    "total": 1,
    "success": 1,
    "failed": 0,
    "retrying": 0,
    "idempotent_hit": 0
  },
  "db_metrics": {
    "success": 42,
    "failed": 2,
    "retrying": 0
  }
}
```

> `in_process_metrics` 是当前进程内统计（脚本结束后归零）。
> `db_metrics` 来自 `task_runs` 表，跨进程持久化。

---

## OpenClaw 调度配置模板

```yaml
# openclaw-plantcare-schedule.yaml
jobs:
  - name: plantcare_telemetry_device001
    schedule: "*/15 * * * *"   # 每 15 分钟
    command: >
      python -m src.jobs.process_telemetry
      --input-json '{"run_key":"telemetry-device_001-{{ts}}","device_id":"device_001","telemetry":{{device_001_payload}}}'
    working_dir: /path/to/ai-plant-care/software
    timeout_seconds: 60
    on_failure: retry
    max_retries: 3

  - name: plantcare_mood_plant001
    schedule: "0 8 * * *"      # 每天早 8 点
    command: >
      python -m src.jobs.generate_mood_context
      --input-json '{"run_key":"mood-plant_001-{{date}}","plant_id":"plant_001","window":"7d"}'
    working_dir: /path/to/ai-plant-care/software
    timeout_seconds: 30
    on_failure: alert
```

---

## 通用错误处理规则

| exit code | status 字段  | 含义                   | OpenClaw 处置 |
| --------- | ------------ | ---------------------- | ------------- |
| 0         | `success`    | 正常完成（含幂等命中）  | 记录成功       |
| 1         | `failed`     | 执行失败               | 触发重试 / 告警 |
| 1         | `failed`     | 参数校验失败           | 直接告警，不重试 |
