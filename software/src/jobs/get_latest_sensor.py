"""
get_latest_sensor.py

OpenClaw CLI Skill – 获取设备最新传感器读数（只读）。

用法：
    python -m src.jobs.get_latest_sensor --device-id device_001

成功：stdout 输出 {"status":"success","sensor":{...}}，exit 0
失败：stdout 输出 {"status":"failed","error":"..."}，exit 1
"""

import src.jobs._bootstrap  # noqa: F401 – must be first
import argparse
import json
import sys

from services.data_service import get_sensor_by_device


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Get latest sensor reading (OpenClaw CLI Skill)")
    parser.add_argument("--device-id", required=True, help="Device ID")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        sensor = get_sensor_by_device(args.device_id)
        if not sensor:
            print(json.dumps({"status": "failed", "error": f"No sensor data found for device: {args.device_id}"}))
            sys.exit(1)

        print(json.dumps(
            {"status": "success", "device_id": args.device_id, "sensor": sensor},
            ensure_ascii=False,
            default=str,
        ))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status": "failed", "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
