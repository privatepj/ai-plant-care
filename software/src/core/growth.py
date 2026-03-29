from typing import Dict, List

from models.plant import Plant, SensorData

from .health_score import calculate_health_score


def analyze_growth(plant: Plant, sensors: List[SensorData]) -> Dict:
    """
    基于植物档案 + 设备最近传感器历史，生成生长分析结果。
    这里是轻量规则分析（非 ML），便于在 SQLite 中落库与可解释展示。
    """
    if not sensors:
        raise ValueError("sensors is empty")

    # 确保时间顺序正确：最老 -> 最新
    sensors_sorted = sorted(sensors, key=lambda s: (s.timestamp,))
    earliest = sensors_sorted[0]
    latest = sensors_sorted[-1]

    # 复用已有健康度计算
    latest_health = calculate_health_score(plant, latest)

    def avg(values: List[float]) -> float:
        return sum(values) / len(values)

    trend = {
        "soil_humidity_avg": round(avg([s.soil_humidity for s in sensors_sorted]), 2),
        "soil_humidity_change": round(latest.soil_humidity - earliest.soil_humidity, 2),
        "soil_temperature_avg": round(avg([s.soil_temperature for s in sensors_sorted]), 2),
        "soil_temperature_change": round(latest.soil_temperature - earliest.soil_temperature, 2),
        "air_temperature_avg": round(avg([s.air_temperature for s in sensors_sorted]), 2),
        "air_temperature_change": round(latest.air_temperature - earliest.air_temperature, 2),
        "air_humidity_avg": round(avg([s.air_humidity for s in sensors_sorted]), 2),
        "air_humidity_change": round(latest.air_humidity - earliest.air_humidity, 2),
        "light_lux_avg": round(avg([s.light_lux for s in sensors_sorted]), 2),
        "light_lux_change": round(latest.light_lux - earliest.light_lux, 2),
    }

    # 成长阶段的轻量映射：用健康状态 + 趋势变化判断
    # 你后续可以把它替换成更复杂规则或学习结果。
    health_status = latest_health["status"]
    if health_status in ("excellent", "good"):
        growth_stage_result = "生长良好"
    elif health_status == "warning":
        growth_stage_result = "生长受限"
    else:
        growth_stage_result = "胁迫阶段"

    # 也把趋势轻度融合到阶段描述里
    if trend["soil_humidity_change"] < 0 and growth_stage_result != "胁迫阶段":
        growth_stage_result = "生长偏干（需补水）"

    return {
        "health_score": latest_health,
        "trend": trend,
        "growth_stage_result": growth_stage_result,
    }

