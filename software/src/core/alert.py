from models.plant import Plant, SensorData, Alert
from datetime import datetime, timezone
from typing import List, Optional

alert_cooling: dict = {}  # device_id -> last_alert_time

def check_alerts(plant: Plant, sensor: SensorData) -> List[Alert]:
    """检查是否触发告警"""
    alerts = []
    now = datetime.now(timezone.utc).isoformat()
    profile = plant.profile
    
    # 土壤湿度告警
    if sensor.soil_humidity < profile.soil_humidity_min:
        alerts.append(Alert(
            id=f"alert_{plant.id}_soil_humidity_low",
            device_id=plant.device_id,
            alert_type="soil_humidity_low",
            severity="warning",
            message=f"土壤湿度过低: {sensor.soil_humidity}% (阈值: {profile.soil_humidity_min}%)",
            value=sensor.soil_humidity,
            threshold=profile.soil_humidity_min,
            triggered_at=now
        ))
    
    # 空气温度告警
    if sensor.air_temperature < profile.air_temperature_min:
        alerts.append(Alert(
            id=f"alert_{plant.id}_air_temp_low",
            device_id=plant.device_id,
            alert_type="air_temperature_low",
            severity="warning",
            message=f"空气温度过低: {sensor.air_temperature}°C (阈值: {profile.air_temperature_min}°C)",
            value=sensor.air_temperature,
            threshold=profile.air_temperature_min,
            triggered_at=now
        ))
    elif sensor.air_temperature > profile.air_temperature_max:
        alerts.append(Alert(
            id=f"alert_{plant.id}_air_temp_high",
            device_id=plant.device_id,
            alert_type="air_temperature_high",
            severity="warning",
            message=f"空气温度过高: {sensor.air_temperature}°C (阈值: {profile.air_temperature_max}°C)",
            value=sensor.air_temperature,
            threshold=profile.air_temperature_max,
            triggered_at=now
        ))
    
    # 光照告警
    if sensor.light_lux < profile.light_min_lux:
        alerts.append(Alert(
            id=f"alert_{plant.id}_light_low",
            device_id=plant.device_id,
            alert_type="light_low",
            severity="info",
            message=f"光照不足: {sensor.light_lux} lux (阈值: {profile.light_min_lux} lux)",
            value=sensor.light_lux,
            threshold=profile.light_min_lux,
            triggered_at=now
        ))
    
    return alerts
