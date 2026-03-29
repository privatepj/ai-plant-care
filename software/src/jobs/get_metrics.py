"""
get_metrics.py

OpenClaw CLI Skill – 获取当前进程内任务执行指标（只读）。

注意：指标为进程内存统计，重启后归零。
      如需跨进程持久化指标，请查询 task_runs 表。

用法：
    python -m src.jobs.get_metrics

成功：stdout 输出 {"status":"success","metrics":{...}}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import json
import sys

from db.sqlite_client import get_connection
from services.task_runner import TASK_METRICS, utc_now_iso


def get_db_metrics() -> dict:
    """从 task_runs 表聚合持久化统计。"""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT status, COUNT(*) as cnt FROM task_runs GROUP BY status"
        )
        rows = cur.fetchall()
        conn.close()
        return {row["status"]: row["cnt"] for row in rows}
    except Exception:
        return {}


def main() -> None:
    try:
        db_stats = get_db_metrics()
        output = {
            "status": "success",
            "generated_at": utc_now_iso(),
            "in_process_metrics": TASK_METRICS,
            "db_metrics": db_stats,
        }
        print(json.dumps(output, ensure_ascii=False, default=str))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
