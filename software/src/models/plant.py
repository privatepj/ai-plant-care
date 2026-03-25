from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class PlantProfile(BaseModel):
    soil_humidity_min: float = 50
    soil_humidity_optimal: float = 60
    soil_humidity_max: float = 80
    soil_temperature_min: float = 15
    soil_temperature_optimal: float = 22
    soil_temperature_max: float = 30
    air_temperature_min: float = 18
    air_temperature_optimal: float = 25
    air_temperature_max: float = 28
    air_humidity_min: float = 60
    air_humidity_optimal: float = 70
    air_humidity_max: float = 80
    light_min_lux: float = 1000
    light_optimal_lux: float = 8000
    light_max_lux: float = 25000

class Plant(BaseModel):
    id: str
    name: str
    species: str
    profile: PlantProfile
    stage: str = "growth"
    device_id: str
    created_at: str
    last_watered: Optional[str] = None

class SensorData(BaseModel):
    device_id: str
    timestamp: int
    soil_humidity: float
    soil_temperature: float
    air_temperature: float
    air_humidity: float
    light_lux: float
    co2: float
    tank_level: float

class Alert(BaseModel):
    id: str
    device_id: str
    alert_type: str
    severity: str
    message: str
    value: float
    threshold: float
    triggered_at: str
    resolved_at: Optional[str] = None

class ActionLog(BaseModel):
    id: str
    device_id: str
    action_type: str
    trigger_reason: str
    start_time: str
    end_time: Optional[str] = None
    duration: Optional[int] = None
    result: str

class Device(BaseModel):
    id: str
    name: str
    location: str
    status: str
    last_seen: str
