# 🌱 AI智能植物养护系统

智能植物养护系统软件，支持多维度环境监测、智能决策与自动干预。

## 项目结构

```
project/
├── docs/           # 项目文档
├── hardware/       # 硬件开发 (ESP32)
├── software/       # 软件开发
│   └── src/       # 源代码
└── data/          # 数据目录
```

## 快速开始

```bash
cd software
pip install -r requirements.txt
python src/main.py
```

可选环境变量：

- `PLANTCARE_DB_PATH`：SQLite 数据库路径
- `OPENCLAW_TASK_TOKEN`：OpenClaw 任务接口鉴权 token
- `TASK_MAX_ATTEMPTS`：任务最大重试次数（默认 3）
- `ALERT_COOLDOWN_SECONDS`：告警冷却时间（默认 600）
- `DECISION_COOLDOWN_SECONDS`：决策冷却时间（默认 600）

## API文档

启动服务后访问: http://localhost:8000/docs

## OpenClaw 调度契约（HTTP）

当设置了 `OPENCLAW_TASK_TOKEN` 时，以下接口必须携带 Header：`x-openclaw-token: <token>`。

- `POST /api/tasks/process-telemetry`
  - 用于 OpenClaw 定时触发遥测处理（入库 + 分析 + 告警 + 决策）
  - 请求示例：

```json
{
  "run_key": "telemetry-device_001-1710000000",
  "device_id": "device_001",
  "telemetry": {
    "timestamp": 1710000000,
    "soil_humidity": 51,
    "soil_temperature": 23,
    "air_temperature": 24,
    "air_humidity": 62,
    "light_lux": 9000,
    "co2": 500,
    "tank_level": 78
  },
  "trigger_source": "openclaw",
  "max_attempts": 3
}
```

- `POST /api/tasks/generate-mood-context`
  - 用于 OpenClaw 定时生成植物上下文
- `GET /api/tasks/{run_id}`
  - 查询任务状态（`running/success/failed/retrying`）
- `POST /api/tasks/retry`
  - 按 `run_id` 执行补偿重放（保留原 payload，生成新 run_key）
- `GET /api/tasks/metrics`
  - 返回基础任务指标：总量/成功/失败/重试/幂等命中

幂等语义：

- `run_key` 全局唯一；重复触发同一 `run_key` 会直接返回历史任务，不重复执行。

## License

MIT
