# PlantCare OpenClaw Failure SOP

> **v2 – CLI Skill 模式（2026-03-26 更新）**
>
> 所有"执行类"接口已迁移为 CLI Job 脚本（JSON IO）。
> 失败处理方式从"POST HTTP retry"改为"执行 `retry_task.py`"。

---

## 1. 严重度分级

| 级别  | 条件                                        | 目标恢复时间 |
| ----- | ------------------------------------------- | ------------ |
| SEV-1 | 遥测处理和心情生成任务同时不可用 > 15 分钟 | 30 分钟      |
| SEV-2 | 单任务失败率 > 20%（10 分钟窗口）          | 60 分钟      |
| SEV-3 | 偶发任务失败但补偿成功                      | 次日处理     |

---

## 2. 错误类别矩阵

| exit code | error 内容特征                         | 类别            | 重试策略                     | 负责方           |
| --------- | -------------------------------------- | --------------- | ---------------------------- | ---------------- |
| 1         | `Missing fields` / `Invalid JSON`      | 参数错误        | 不重试，触发配置告警          | 应用配置负责人   |
| 1         | `Plant not found` / `Device not found` | 资源不存在      | 不重试，通知数据质量负责人    | 应用负责人       |
| 1         | `No sensor data found`                 | 数据缺失        | 等待下次调度                  | 设备负责人       |
| 1         | 其他 RuntimeError                      | transient 故障  | 指数退避重试，最多 2 次补偿   | 调度器 + oncall  |
| 超时      | 进程未退出                             | 进程卡死        | Kill 并告警                  | oncall           |

---

## 3. 故障处理工作流

### Step 1: 识别失败任务

- 输入：OpenClaw 失败任务记录（exit code、stdout 内容）
- 操作：从 stdout JSON 提取 `run_id`（如有）、`error`、`job_name`
- 输出：故障上下文就绪
- 特殊处理：若 stdout 为空或非 JSON，判定为进程启动失败，升级为 SEV-1

### Step 2: 查询任务详情

- 输入：`run_id`
- 操作：

  ```bash
  python -m src.jobs.get_metrics
  # 或直接查询 DB
  sqlite3 data/plantcare.db "SELECT * FROM task_runs WHERE run_id='<run_id>';"
  ```

- 输出：当前状态、错误详情、尝试次数
- 特殊处理：若 `run_id` 不在 DB，说明任务从未执行，视为调度问题升级

### Step 3: 判断可重试性

- **可重试**：网络抖动、DB 锁、上游超时等 transient 错误
- **不可重试**：参数错误、资源不存在、DB 文件损坏

### Step 4: 执行补偿（可重试时）

```bash
python -m src.jobs.retry_task --run-id <run_id>
```

- 最多补偿 2 次
- 每次补偿完成后检查 exit code 和输出 JSON
- 成功（exit 0 + `status: success`）：记录并关闭故障

### Step 5: 仍未恢复则升级

升级 oncall 并附带：
- `run_id`、`run_key`、`job_name`
- 最新 error 内容
- 尝试次数与时间戳
- DB 中 `task_runs` 表最新状态

---

## 4. Oncall 消息模板

```text
[PlantCare OpenClaw Incident]
severity   : SEV-2
job_name   : process_telemetry
run_id     : <run_id>
run_key    : <run_key>
status     : failed
attempts   : <n>
last_error : <error_message>
action_taken: retry_task.py 补偿 2 次，仍失败
requested_support: app owner 排查 server 日志与 DB 状态
```

---

## 5. 事后检查清单

- [ ] 确认失败是 transient 还是配置缺陷。
- [ ] 确认 `run_key` 生成无碰撞、无格式漂移。
- [ ] 确认 DB 文件权限与磁盘空间正常。
- [ ] 记录 MTTR 和根因到事件追踪系统。
- [ ] 添加预防措施（监控规则、工作流护栏、数据校验）。
