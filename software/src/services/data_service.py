import json
from pathlib import Path

# 模拟数据
PLANTS = [
    {
        "id": "plant_001",
        "name": "绿萝",
        "species": "Epipremnum_aureum",
        "profile": {
            "soil_humidity_min": 50,
            "soil_humidity_optimal": 60,
            "soil_humidity_max": 80,
            "soil_temperature_min": 15,
            "soil_temperature_optimal": 22,
            "soil_temperature_max": 30,
            "air_temperature_min": 18,
            "air_temperature_optimal": 25,
            "air_temperature_max": 28,
            "air_humidity_min": 60,
            "air_humidity_optimal": 70,
            "air_humidity_max": 80,
            "light_min_lux": 1000,
            "light_optimal_lux": 8000,
            "light_max_lux": 25000
        },
        "stage": "growth",
        "device_id": "device_001",
        "created_at": "2026-03-01T10:00:00Z",
        "last_watered": "2026-03-20T10:30:00Z"
    },
    {
        "id": "plant_002",
        "name": "吊兰",
        "species": "Chlorophytum_comosum",
        "profile": {
            "soil_humidity_min": 40,
            "soil_humidity_optimal": 55,
            "soil_humidity_max": 70,
            "soil_temperature_min": 12,
            "soil_temperature_optimal": 20,
            "soil_temperature_max": 28,
            "air_temperature_min": 15,
            "air_temperature_optimal": 22,
            "air_temperature_max": 30,
            "air_humidity_min": 50,
            "air_humidity_optimal": 65,
            "air_humidity_max": 85,
            "light_min_lux": 2000,
            "light_optimal_lux": 10000,
            "light_max_lux": 30000
        },
        "stage": "growth",
        "device_id": "device_002",
        "created_at": "2026-03-05T10:00:00Z",
        "last_watered": "2026-03-21T14:00:00Z"
    },
    {
        "id": "plant_003",
        "name": "多肉",
        "species": "Succulent",
        "profile": {
            "soil_humidity_min": 20,
            "soil_humidity_optimal": 30,
            "soil_humidity_max": 50,
            "soil_temperature_min": 10,
            "soil_temperature_optimal": 20,
            "soil_temperature_max": 35,
            "air_temperature_min": 10,
            "air_temperature_optimal": 20,
            "air_temperature_max": 35,
            "air_humidity_min": 30,
            "air_humidity_optimal": 50,
            "air_humidity_max": 70,
            "light_min_lux": 5000,
            "light_optimal_lux": 15000,
            "light_max_lux": 40000
        },
        "stage": "dormant",
        "device_id": "device_003",
        "created_at": "2026-03-10T10:00:00Z",
        "last_watered": "2026-03-15T09:00:00Z"
    }
]

SENSORS = [
    {
        "device_id": "device_001",
        "timestamp": 1700000000,
        "soil_humidity": 45,
        "soil_temperature": 22,
        "air_temperature": 23,
        "air_humidity": 65,
        "light_lux": 5000,
        "co2": 450,
        "tank_level": 80
    },
    {
        "device_id": "device_002",
        "timestamp": 1700000000,
        "soil_humidity": 38,
        "soil_temperature": 18,
        "air_temperature": 20,
        "air_humidity": 55,
        "light_lux": 8000,
        "co2": 500,
        "tank_level": 70
    },
    {
        "device_id": "device_003",
        "timestamp": 1700000000,
        "soil_humidity": 25,
        "soil_temperature": 20,
        "air_temperature": 22,
        "air_humidity": 45,
        "light_lux": 15000,
        "co2": 400,
        "tank_level": 90
    }
]

DEVICES = [
    {"id": "device_001", "name": "绿萝监测仪", "location": "客厅", "status": "online", "last_seen": "2026-03-24T15:00:00Z"},
    {"id": "device_002", "name": "吊兰监测仪", "location": "卧室", "status": "online", "last_seen": "2026-03-24T15:00:00Z"},
    {"id": "device_003", "name": "多肉监测仪", "location": "阳台", "status": "online", "last_seen": "2026-03-24T15:00:00Z"}
]

def get_plants():
    return PLANTS

def get_devices():
    return DEVICES

def get_sensor_by_device(device_id: str):
    for s in SENSORS:
        if s["device_id"] == device_id:
            return s
    return None

def get_plant_by_id(plant_id: str):
    for p in PLANTS:
        if p["id"] == plant_id:
            return p
    return None
