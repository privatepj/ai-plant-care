from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.plant import Plant, SensorData, Device, Alert, ActionLog
from core.health_score import calculate_health_score
from core.decision import make_decision
from core.alert import check_alerts
from services.data_service import get_plants, get_devices, get_sensor_by_device, get_plant_by_id

app = FastAPI(title="AI植物养护系统 API", version="1.0.0")

@app.get("/")
def root():
    return {"message": "AI植物养护系统 API", "version": "1.0.0"}

@app.get("/api/plants")
def list_plants():
    """获取植物列表"""
    plants = get_plants()
    return {"total": len(plants), "plants": plants}

@app.get("/api/plants/{plant_id}")
def get_plant(plant_id: str):
    """获取植物详情"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant

@app.get("/api/plants/{plant_id}/health")
def get_plant_health(plant_id: str):
    """获取植物健康度评分"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    sensor = get_sensor_by_device(plant["device_id"])
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    
    plant_obj = Plant(**plant)
    sensor_obj = SensorData(**sensor)
    health = calculate_health_score(plant_obj, sensor_obj)
    return health

@app.get("/api/plants/{plant_id}/decision")
def get_plant_decision(plant_id: str):
    """获取养护决策"""
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    sensor = get_sensor_by_device(plant["device_id"])
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    
    plant_obj = Plant(**plant)
    sensor_obj = SensorData(**sensor)
    decision = make_decision(plant_obj, sensor_obj)
    return decision

@app.get("/api/devices")
def list_devices():
    """获取设备列表"""
    devices = get_devices()
    return {"total": len(devices), "devices": devices}

@app.get("/api/sensors/{device_id}")
def get_sensor_data(device_id: str):
    """获取传感器数据"""
    sensor = get_sensor_by_device(device_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    return sensor

@app.get("/api/alerts")
def list_alerts():
    """获取告警列表"""
    alerts = []
    for plant in get_plants():
        sensor = get_sensor_by_device(plant["device_id"])
        if sensor:
            plant_obj = Plant(**plant)
            sensor_obj = SensorData(**sensor)
            plant_alerts = check_alerts(plant_obj, sensor_obj)
            alerts.extend([a.model_dump() for a in plant_alerts])
    return {"total": len(alerts), "alerts": alerts}

@app.get("/api/stats/{device_id}")
def get_stats(device_id: str):
    """获取设备统计"""
    sensor = get_sensor_by_device(device_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Device not found")
    return {
        "device_id": device_id,
        "soil_humidity": sensor["soil_humidity"],
        "soil_temperature": sensor["soil_temperature"],
        "air_temperature": sensor["air_temperature"],
        "air_humidity": sensor["air_humidity"],
        "light_lux": sensor["light_lux"],
        "tank_level": sensor["tank_level"]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
