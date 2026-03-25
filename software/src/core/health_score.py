from ..models.plant import Plant, SensorData
import math

def calculate_health_score(plant: Plant, sensor: SensorData) -> dict:
    """计算植物健康度评分 (0-100)"""
    
    scores = []
    
    # 土壤湿度评分
    profile = plant.profile
    h = sensor.soil_humidity
    if profile.soil_humidity_min <= h <= profile.soil_humidity_optimal:
        soil_h_score = 100
    elif profile.soil_humidity_optimal < h <= profile.soil_humidity_max:
        soil_h_score = 100 - (h - profile.soil_humidity_optimal) * 5
    elif h < profile.soil_humidity_min:
        soil_h_score = max(0, 100 - (profile.soil_humidity_min - h) * 5)
    else:
        soil_h_score = max(0, 100 - (h - profile.soil_humidity_max) * 5)
    scores.append(soil_h_score)
    
    # 土壤温度评分
    t = sensor.soil_temperature
    if profile.soil_temperature_min <= t <= profile.soil_temperature_optimal:
        soil_t_score = 100
    elif profile.soil_temperature_optimal < t <= profile.soil_temperature_max:
        soil_t_score = 100 - (t - profile.soil_temperature_optimal) * 10
    elif t < profile.soil_temperature_min:
        soil_t_score = max(0, 100 - (profile.soil_temperature_min - t) * 10)
    else:
        soil_t_score = max(0, 100 - (t - profile.soil_temperature_max) * 10)
    scores.append(soil_t_score)
    
    # 空气温度评分
    at = sensor.air_temperature
    if profile.air_temperature_min <= at <= profile.air_temperature_optimal:
        air_t_score = 100
    elif profile.air_temperature_optimal < at <= profile.air_temperature_max:
        air_t_score = 100 - (at - profile.air_temperature_optimal) * 10
    elif at < profile.air_temperature_min:
        air_t_score = max(0, 100 - (profile.air_temperature_min - at) * 10)
    else:
        air_t_score = max(0, 100 - (at - profile.air_temperature_max) * 10)
    scores.append(air_t_score)
    
    # 空气湿度评分
    ah = sensor.air_humidity
    if profile.air_humidity_min <= ah <= profile.air_humidity_optimal:
        air_h_score = 100
    elif profile.air_humidity_optimal < ah <= profile.air_humidity_max:
        air_h_score = 100 - (ah - profile.air_humidity_optimal) * 5
    elif ah < profile.air_humidity_min:
        air_h_score = max(0, 100 - (profile.air_humidity_min - ah) * 5)
    else:
        air_h_score = max(0, 100 - (ah - profile.air_humidity_max) * 5)
    scores.append(air_h_score)
    
    # 光照评分
    l = sensor.light_lux
    if profile.light_min_lux <= l <= profile.light_optimal_lux:
        light_score = 100
    elif profile.light_optimal_lux < l <= profile.light_max_lux:
        light_score = 100 - (l - profile.light_optimal_lux) * 0.02
    elif l < profile.light_min_lux:
        light_score = max(0, 100 - (profile.light_min_lux - l) * 0.02)
    else:
        light_score = max(0, 100 - (l - profile.light_max_lux) * 0.02)
    scores.append(light_score)
    
    avg_score = sum(scores) / len(scores)
    
    return {
        "plant_id": plant.id,
        "plant_name": plant.name,
        "overall_score": round(avg_score, 1),
        "soil_humidity_score": round(soil_h_score, 1),
        "soil_temperature_score": round(soil_t_score, 1),
        "air_temperature_score": round(air_t_score, 1),
        "air_humidity_score": round(air_h_score, 1),
        "light_score": round(light_score, 1),
        "status": "excellent" if avg_score >= 90 else "good" if avg_score >= 70 else "warning" if avg_score >= 50 else "critical"
    }
