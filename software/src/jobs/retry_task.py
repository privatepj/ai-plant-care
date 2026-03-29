"""
retry_task.py

OpenClaw CLI Skill – 重放一个失败或重试中的任务。

用法：
    python -m src.jobs.retry_task --run-id <run_id>

成功：stdout 输出 {"status":"success","task_run":{...}}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import argparse
import json
import sys
import uuid

from services.data_service import get_task_run_by_id
from services.task_runner import run_task


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Retry a failed task run (OpenClaw CLI Skill)")
    parser.add_argument("--run-id", required=True, help="run_id of the task to retry")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        task = get_task_run_by_id(args.run_id)
        if not task:
            print(json.dumps({"status": "failed", "error": f"Task run not found: {args.run_id}"}))
            sys.exit(1)

        if task["status"] not in ("failed", "retrying"):
            print(json.dumps({
                "status": "failed",
                "error": f"Task status '{task['status']}' does not support retry",
            }))
            sys.exit(1)

        payload_raw = task.get("payload_json")
        if not payload_raw:
            print(json.dumps({"status": "failed", "error": "Task payload missing, cannot retry"}))
            sys.exit(1)

        payload = json.loads(payload_raw)
        new_run_key = f'{task["run_key"]}-replay-{uuid.uuid4()}'

        result = run_task(
            job_name=task["job_name"],
            run_key=new_run_key,
            payload=payload,
            trigger_source="manual_retry",
            max_attempts=task["max_attempts"],
        )
        print(json.dumps(result, ensure_ascii=False, default=str))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
