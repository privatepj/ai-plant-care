# OpenClaw HTTP Templates for PlantCare

## 1. Variables

Set these variables in OpenClaw secret/environment configuration:

- `PLANTCARE_BASE_URL`
- `OPENCLAW_TASK_TOKEN`
- `DEVICE_ID`
- `PLANT_ID`

## 2. Trigger Process Telemetry

```bash
curl -X POST "${PLANTCARE_BASE_URL}/api/tasks/process-telemetry" \
  -H "Content-Type: application/json" \
  -H "x-openclaw-token: ${OPENCLAW_TASK_TOKEN}" \
  -d '{
    "run_key": "telemetry-device_001-1710000000",
    "device_id": "device_001",
    "telemetry": {
      "timestamp": 1710000000,
      "soil_humidity": 50.5,
      "soil_temperature": 22.2,
      "air_temperature": 24.1,
      "air_humidity": 63.3,
      "light_lux": 8800,
      "co2": 490,
      "tank_level": 79
    },
    "trigger_source": "openclaw",
    "max_attempts": 3
  }'
```

Expected result:
- `idempotent` boolean
- `task_run.run_id`
- `task_run.status`

## 3. Trigger Generate Mood Context

```bash
curl -X POST "${PLANTCARE_BASE_URL}/api/tasks/generate-mood-context" \
  -H "Content-Type: application/json" \
  -H "x-openclaw-token: ${OPENCLAW_TASK_TOKEN}" \
  -d '{
    "run_key": "mood-plant_001-7d-202603261730",
    "plant_id": "plant_001",
    "window": "7d",
    "trigger_source": "openclaw",
    "max_attempts": 3
  }'
```

## 4. Poll Task Status

```bash
curl -X GET "${PLANTCARE_BASE_URL}/api/tasks/<run_id>" \
  -H "x-openclaw-token: ${OPENCLAW_TASK_TOKEN}"
```

Terminal statuses:
- `success`
- `failed`

Transient statuses:
- `running`
- `retrying`

## 5. Compensation Retry

```bash
curl -X POST "${PLANTCARE_BASE_URL}/api/tasks/retry" \
  -H "Content-Type: application/json" \
  -H "x-openclaw-token: ${OPENCLAW_TASK_TOKEN}" \
  -d '{
    "run_id": "9b676398-f6ca-4cb1-8b6a-0e8c49f29009"
  }'
```

Use this only when original task status is `failed` or `retrying`.

## 6. Metrics and Health Check

```bash
curl -X GET "${PLANTCARE_BASE_URL}/api/tasks/metrics" \
  -H "x-openclaw-token: ${OPENCLAW_TASK_TOKEN}"
```

Track fields:
- `metrics.total`
- `metrics.success`
- `metrics.failed`
- `metrics.retrying`
- `metrics.idempotent_hit`

## 7. OpenClaw Workflow Pseudocode

```text
1) Generate run_key
2) POST task endpoint
3) Extract run_id
4) Poll status with backoff [2s, 4s, 8s, 16s]
5) If success -> finish
6) If failed -> POST /api/tasks/retry
7) If timeout -> alert oncall
```
