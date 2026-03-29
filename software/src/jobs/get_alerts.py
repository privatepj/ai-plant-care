"""
get_alerts.py

OpenClaw CLI Skill – 获取植物最近告警列表（只读）。

用法：
    python -m src.jobs.get_alerts --plant-id plant_001 [--limit 10]

成功：stdout 输出 {"status":"success","alerts":[...]}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import argparse
import json
import sys

from services.data_service import get_plant_by_id, list_recent_alerts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Get recent plant alerts (OpenClaw CLI Skill)")
    parser.add_argument("--plant-id", required=True, help="Plant ID")
    parser.add_argument("--limit", type=int, default=10, help="Max number of alerts to return (default: 10)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        plant = get_plant_by_id(args.plant_id)
        if not plant:
            print(json.dumps({"status": "failed", "error": f"Plant not found: {args.plant_id}"}))
            sys.exit(1)

        alerts = list_recent_alerts(args.plant_id, limit=args.limit)
        print(json.dumps(
            {"status": "success", "plant_id": args.plant_id, "total": len(alerts), "alerts": alerts},
            ensure_ascii=False,
            default=str,
        ))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
