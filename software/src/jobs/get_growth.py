"""
get_growth.py

OpenClaw CLI Skill – 获取植物最新生长快照（只读）。

用法：
    python -m src.jobs.get_growth --plant-id plant_001

成功：stdout 输出 {"status":"success","snapshot":{...}}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import argparse
import json
import sys

from services.data_service import get_latest_growth_snapshot, get_plant_by_id


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Get latest plant growth snapshot (OpenClaw CLI Skill)")
    parser.add_argument("--plant-id", required=True, help="Plant ID")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        plant = get_plant_by_id(args.plant_id)
        if not plant:
            print(json.dumps({"status": "failed", "error": f"Plant not found: {args.plant_id}"}))
            sys.exit(1)

        snapshot = get_latest_growth_snapshot(args.plant_id)
        if not snapshot:
            print(json.dumps({"status": "failed", "error": "No growth snapshot available yet"}))
            sys.exit(1)

        print(json.dumps({"status": "success", "plant_id": args.plant_id, "snapshot": snapshot}, ensure_ascii=False, default=str))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
