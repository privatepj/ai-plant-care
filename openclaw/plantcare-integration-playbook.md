# PlantCare OpenClaw Integration Playbook

> **v2 – CLI Skill 模式（2026-03-26 更新）**
>
> 本版本已将所有"执行类"接口从 HTTP Service 迁移为 **CLI Job 脚本**（JSON IO）。
> OpenClaw 通过 `ExecuteCommand` 直接调用脚本，不再依赖 HTTP 服务常驻。
> Web 看板作为独立可选服务（`web_app.py`），启停不影响调度。

---

## 1. 目标与范围

本 Playbook 规范 OpenClaw 如何调度、执行、重试、观测 PlantCare 任务。

适用场景：
- 定时遥测处理
- 定时心情上下文生成
- 失败补偿与重放
- 日常运营与故障处理

不涉及：
- 应用代码细节变更
- 基础设施资源申请

---

## 2. CLI Skill 脚本清单

| 脚本模块                              | 用途                           | 类型   |
| ------------------------------------- | ------------------------------ | ------ |
| `src.jobs.process_telemetry`          | 处理传感器遥测，生成快照/告警/决策 | 执行类 |
| `src.jobs.generate_mood_context`      | 生成植物心情分析上下文          | 执行类 |
| `src.jobs.retry_task`                 | 重放失败或重试中的任务          | 执行类 |
| `src.jobs.get_growth`                 | 查询植物最新生长快照            | 只读类 |
| `src.jobs.get_alerts`                 | 查询植物最近告警列表            | 只读类 |
| `src.jobs.get_latest_sensor`          | 查询设备最新传感器读数          | 只读类 |
| `src.jobs.get_metrics`                | 查询任务执行指标                | 只读类 |

**调用方式**：

```bash
cd /path/to/ai-plant-care/software
python -m src.jobs.<script_name> [--input-json '<json>' | --<arg> <value>]
```

详细示例参见 `examples-cli-jobs.md`。

---

## 3. 安全与鉴权

CLI 脚本本身不做 token 鉴权（调用权限由 OpenClaw 工作目录/用户/文件权限控制）。

若部署在共享环境，建议：
- 通过 OS 用户隔离执行权限
- 将 DB 文件权限设为 `600`
- 敏感环境变量（如 `ALERT_COOLDOWN_SECONDS`）通过 OpenClaw secret store 注入

若同时保留 HTTP 补丁接口（见 `main.py`），接口鉴权仍使用 `OPENCLAW_TASK_TOKEN` 环境变量。

---

## 4. 契约与幂等性

### 必填字段（执行类脚本）

| 字段             | 说明                             |
| ---------------- | -------------------------------- |
| `run_key`        | 全局唯一幂等键                   |
| `trigger_source` | 调度来源，建议填 `"openclaw"`    |
| `max_attempts`   | 应用侧最大重试次数，默认 3       |

### run_key 生成规则

- 遥测处理：`telemetry-{device_id}-{timestamp}`
- 心情上下文：`mood-{plant_id}-{window}-{yyyyMMddHHmm}`

### 幂等行为

- 同一 `run_key` 重复调用：直接返回历史执行结果，**不重复执行业务逻辑**。
- 返回结果中 `"idempotent": true` 表明命中历史记录。
- OpenClaw 同一逻辑运行内的重试不应修改 `run_key`。

---

## 5. 状态模型

```
running → success
        → retrying → success
                   → failed
```

| 状态       | 含义                     |
| ---------- | ------------------------ |
| `running`  | 已接受，执行中           |
| `success`  | 最终成功                 |
| `retrying` | 失败但仍可重试           |
| `failed`   | 最终失败，需补偿         |

---

## 6. 调度工作流

```mermaid
flowchart LR
schedule[OpenClaw 定时触发] --> execScript[ExecuteCommand: CLI Job 脚本]
execScript -->|exit 0 + status:success| successPath[记录成功]
execScript -->|exit 1 + status:failed| retryBranch{可重试?}
retryBranch -->|是 retryable| waitBackoff[等待退避]
waitBackoff --> execScript
retryBranch -->|否 non-retryable| escalate[告警 oncall]
execScript -->|超时| escalate
```

### 默认调度频率

- 遥测处理：每 15 分钟一次
- 心情上下文生成：每天早 8 点

### 退避策略

- OpenClaw 侧：等待 2^attempt 秒（2s → 4s → 8s）
- 应用侧 `max_attempts`：默认 3

---

## 7. 执行模板

### 7.1 定时遥测处理

**输入**：
- `device_id`
- 最新遥测数据 payload
- 生成的 `run_key`

**执行**：

```bash
python -m src.jobs.process_telemetry --input-json '{
  "run_key": "telemetry-device_001-{{ts}}",
  "device_id": "device_001",
  "trigger_source": "openclaw",
  "max_attempts": 3,
  "telemetry": { ...设备上报数据... }
}'
```

**输出**：`status: success`，包含 `snapshot_count`、`alert_count`、`action_count`

**失败处理**：
- 设备不存在（exit 1 + error 含 "Device not found"）：停止重试，通知数据质量负责人
- 其他错误：按退避策略重试

### 7.2 定时心情上下文生成

**输入**：`plant_id`、`window`、`run_key`

**执行**：

```bash
python -m src.jobs.generate_mood_context --input-json '{
  "run_key": "mood-plant_001-7d-{{yyyyMMddHHmm}}",
  "plant_id": "plant_001",
  "window": "7d",
  "trigger_source": "openclaw"
}'
```

**输出**：`status: success`，包含 `context` 和 `for_openclaw.input_json`

**失败处理**：
- 植物不存在：停止重试，触发配置告警

---

## 8. 补偿 SOP

**触发条件**：
- 脚本 exit 1（最终失败）
- OpenClaw 超时未完成

**处理流程**：

1. 查看 `task_runs` 表或通过 `get_metrics.py` 确认失败 `run_id`。
2. 判断失败类别：
   - 可重试（transient）：网络/DB 锁/上游超时
   - 不可重试（non-retryable）：参数错误/资源不存在
3. 可重试时，执行：

   ```bash
   python -m src.jobs.retry_task --run-id <run_id>
   ```

4. 查看新 `run_id` 状态，确认成功。
5. 两次补偿仍失败，升级 oncall。

---

## 9. 可观测性标准

### 日志字段（最低要求）

每条任务步骤日志包含：
- `trace_id`、`run_id`、`job_name`、`step`、`duration_ms`、`result`、`error_code`

日志示例：

```
INFO task_step trace_id=xxx run_id=yyy job_name=process_telemetry step=insert_sensor_data duration_ms=5 result=ok error_code=
INFO task_step trace_id=xxx run_id=yyy job_name=process_telemetry step=task_done duration_ms=123 result=success error_code=
```

### 指标（最低要求）

通过 `python -m src.jobs.get_metrics` 查询：
- `db_metrics.success`、`db_metrics.failed`、`db_metrics.retrying`

### 告警阈值

- 连续失败 ≥ 3 次：触发 oncall
- 5 分钟成功率 < 95%：触发 oncall
- 单次执行时间 > 60s：触发超时告警

---

## 10. 每日运营检查清单

- [ ] 查看 `python -m src.jobs.get_metrics` 输出，对比昨日基线。
- [ ] 检查 OpenClaw 任务历史，确认所有 failed 任务均已补偿。
- [ ] 确认遥测处理和心情生成任务按预期频率执行。
- [ ] 检查 `task_runs` 表中 `retrying` 状态数量（应趋近 0）。

---

## 11. 上线检查清单

- 安全
  - [ ] 执行目录权限已限制（仅 OpenClaw 运行用户可访问）
  - [ ] DB 文件权限已设置（`chmod 600 data/plantcare.db`）
- 契约
  - [ ] `run_key` 生成规则已按第 4 节配置
  - [ ] `trigger_source` 统一填写 `"openclaw"`
- 可靠性
  - [ ] 退避策略已在 OpenClaw 任务配置中设置
  - [ ] 补偿工作流已测试
- 可观测性
  - [ ] 日志字段完整
  - [ ] 指标查询可用（`get_metrics.py`）
  - [ ] 告警阈值已启用

---

## 12. 回归验收用例

1. **幂等重复执行**
   - 同一 `run_key` 调用 10 次
   - 期望：仅执行一次业务逻辑，其余返回 `idempotent: true`

2. **失败重放**
   - 模拟一次 retryable 失败，执行 `retry_task.py`
   - 期望：新 run 成功并可追踪

3. **异常路径处理**
   - 传入不存在的 `device_id` 或 `plant_id`
   - 期望：exit 1，error 字段明确描述错误，OpenClaw 停止重试并告警

4. **Web 看板独立性**
   - 不启动 `web_app.py` 的情况下正常执行所有 CLI Job 脚本
   - 期望：全部 exit 0，不受 Web 服务影响
