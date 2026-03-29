"""
process_telemetry.py

OpenClaw CLI Skill – 处理传感器遥测数据，完成生长快照 / 告警 / 决策全流程。

用法：
    python -m src.jobs.process_telemetry --input-json '<json>'

输入 JSON 字段：
    run_key        : str   唯一执行键，保证幂等
    device_id      : str   设备 ID
    telemetry      : dict  传感器数据对象
    trigger_source : str   触发来源，默认 "openclaw"
    max_attempts   : int   最大重试次数，默认 3

成功：stdout 输出 {"status":"success",...}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import argparse
import json
import sys

from services.task_runner import DEFAULT_MAX_ATTEMPTS, run_task


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Process device telemetry (OpenClaw CLI Skill)")
    parser.add_argument("--input-json", required=True, help="JSON string with run_key/device_id/telemetry/...")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        payload = json.loads(args.input_json)
    except json.JSONDecodeError as e:
        print(json.dumps({"status": "failed", "error": f"Invalid JSON: {e}"}))
        sys.exit(1)

    required = ("run_key", "device_id", "telemetry")
    missing = [k for k in required if k not in payload]
    if missing:
        print(json.dumps({"status": "failed", "error": f"Missing fields: {missing}"}))
        sys.exit(1)

    try:
        result = run_task(
            job_name="process_telemetry",
            run_key=payload["run_key"],
            payload={"device_id": payload["device_id"], "telemetry": payload["telemetry"]},
            trigger_source=payload.get("trigger_source", "openclaw"),
            max_attempts=int(payload.get("max_attempts", DEFAULT_MAX_ATTEMPTS)),
        )
        print(json.dumps(result, ensure_ascii=False, default=str))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
