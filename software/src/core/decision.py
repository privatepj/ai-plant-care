from models.plant import Plant, SensorData, ActionLog
from datetime import datetime, timezone
from typing import List, Optional
from .health_score import calculate_health_score
from .alert import check_alerts

decision_cooling: dict = {}  # device_id -> last_action_time

def make_decision(plant: Plant, sensor: SensorData) -> dict:
    """智能决策: 基于传感器数据和植物档案生成养护决策"""
    
    decisions = []
    profile = plant.profile
    now = datetime.now(timezone.utc)
    
    # 1. 土壤湿度决策
    if sensor.soil_humidity < profile.soil_humidity_min:
        decisions.append({
            "action": "watering",
            "priority": 1,
            "reason": f"土壤湿度过低 ({sensor.soil_humidity}% < {profile.soil_humidity_min}%)",
            "detail": "建议浇水",
            "duration": 600
        })
    
    # 2. 空气温度决策
    if sensor.air_temperature < profile.air_temperature_min:
        decisions.append({
            "action": "heating",
            "priority": 2,
            "reason": f"空气温度过低 ({sensor.air_temperature}°C < {profile.air_temperature_min}°C)",
            "detail": "建议开启加温设备"
        })
    elif sensor.air_temperature > profile.air_temperature_max:
        decisions.append({
            "action": "cooling",
            "priority": 2,
            "reason": f"空气温度过高 ({sensor.air_temperature}°C > {profile.air_temperature_max}°C)",
            "detail": "建议开启通风或降温设备"
        })
    
    # 3. 光照决策
    if sensor.light_lux < profile.light_min_lux:
        decisions.append({
            "action": "lighting",
            "priority": 3,
            "reason": f"光照不足 ({sensor.light_lux} lux < {profile.light_min_lux} lux)",
            "detail": "建议开启补光灯"
        })
    
    # 4. 空气湿度决策
    if sensor.air_humidity < profile.air_humidity_min:
        decisions.append({
            "action": "humidifying",
            "priority": 3,
            "reason": f"空气湿度过低 ({sensor.air_humidity}% < {profile.air_humidity_min}%)",
            "detail": "建议开启加湿器"
        })
    elif sensor.air_humidity > profile.air_humidity_max:
        decisions.append({
            "action": "dehumidifying",
            "priority": 3,
            "reason": f"空气湿度过高 ({sensor.air_humidity}% > {profile.air_humidity_max}%)",
            "detail": "建议开启除湿设备"
        })
    
    # 按优先级排序
    decisions.sort(key=lambda x: x["priority"])
    
    # 获取健康评分和告警
    health = calculate_health_score(plant, sensor)
    alerts = check_alerts(plant, sensor)
    
    return {
        "plant_id": plant.id,
        "plant_name": plant.name,
        "timestamp": now.isoformat(),
        "current_sensor": {
            "soil_humidity": sensor.soil_humidity,
            "soil_temperature": sensor.soil_temperature,
            "air_temperature": sensor.air_temperature,
            "air_humidity": sensor.air_humidity,
            "light_lux": sensor.light_lux
        },
        "health_score": health,
        "alerts": [a.model_dump() for a in alerts],
        "decisions": decisions,
        "recommended_action": decisions[0]["action"] if decisions else "none"
    }
