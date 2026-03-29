"""
web_app.py

可选的 Web 看板服务（独立 FastAPI 应用）。
仅包含只读 API 接口和 Web UI 页面，不包含任何执行类接口。

启动方式：
    cd software
    uvicorn src.web_app:app --host 0.0.0.0 --port 8001 --reload

不启动此服务不影响 OpenClaw CLI Skill 脚本的正常调度。
"""

import io
import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.plant import Plant, SensorData
from core.health_score import calculate_health_score
from core.alert import check_alerts
from services.data_service import (
    get_plants,
    get_devices,
    get_sensor_by_device,
    get_plant_by_id,
    bind_plant_to_device,
    list_sensor_history_by_device,
    get_latest_growth_snapshot,
    list_growth_snapshots,
    list_recent_alerts,
    list_recent_action_logs,
)

app = FastAPI(title="AI植物养护看板", version="1.0.0", description="只读 Web 看板服务，与 OpenClaw CLI 调度完全解耦")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


# ---------------------------------------------------------------------------
# 只读 REST API
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    return {"service": "AI植物养护看板", "version": "1.0.0", "note": "只读服务，执行类操作请使用 CLI Skill 脚本"}


@app.get("/api/plants")
def list_plants():
    plants = get_plants()
    return {"total": len(plants), "plants": plants}


@app.get("/api/plants/{plant_id}")
def get_plant(plant_id: str):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant


@app.get("/api/plants/{plant_id}/health")
def get_plant_health(plant_id: str):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    sensor = get_sensor_by_device(plant["device_id"])
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    return calculate_health_score(Plant(**plant), SensorData(**sensor))


@app.get("/api/plants/{plant_id}/growth")
def get_plant_growth(plant_id: str):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    snapshot = get_latest_growth_snapshot(plant_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="No growth snapshot available yet; run process_telemetry first")
    return snapshot


@app.get("/api/plants/{plant_id}/growth-history")
def get_plant_growth_history(plant_id: str, limit: int = 10):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    snapshots = list_growth_snapshots(plant_id, limit=limit)
    return {"total": len(snapshots), "snapshots": snapshots}


@app.get("/api/plants/{plant_id}/alerts")
def get_plant_alerts(plant_id: str, limit: int = 20):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    alerts = list_recent_alerts(plant_id, limit=limit)
    return {"total": len(alerts), "plant_id": plant_id, "alerts": alerts}


@app.get("/api/alerts")
def list_all_alerts():
    all_alerts = []
    for plant in get_plants():
        alerts = list_recent_alerts(plant["id"], limit=20)
        all_alerts.extend(alerts)
    all_alerts.sort(key=lambda x: x.get("triggered_at", ""), reverse=True)
    return {"total": len(all_alerts), "alerts": all_alerts}


@app.get("/api/devices")
def list_devices():
    devices = get_devices()
    return {"total": len(devices), "devices": devices}


@app.get("/api/sensors/{device_id}")
def get_sensor_data(device_id: str):
    sensor = get_sensor_by_device(device_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    return sensor


@app.get("/api/devices/{device_id}/telemetry/export.xlsx")
def export_device_telemetry_excel(device_id: str, limit: int = 200):
    history = list_sensor_history_by_device(device_id, limit=limit)
    try:
        from openpyxl import Workbook
    except ImportError as e:
        raise HTTPException(status_code=500, detail="openpyxl not installed") from e

    wb = Workbook()
    ws = wb.active
    ws.title = "telemetry"
    headers = ["timestamp", "soil_humidity", "soil_temperature", "air_temperature",
               "air_humidity", "light_lux", "co2", "tank_level"]
    ws.append(headers)
    for row in history:
        ws.append([row.get(h) for h in headers])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={device_id}_telemetry_{limit}.xlsx"},
    )


# ---------------------------------------------------------------------------
# Web UI 页面
# ---------------------------------------------------------------------------

@app.get("/web/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, recent_limit: int = 10):
    devices = get_devices()
    plants = get_plants()

    devices_with_latest = []
    for d in devices:
        latest_sensor = get_sensor_by_device(d["id"])
        devices_with_latest.append({**d, "latest_sensor": latest_sensor})

    plants_rows = []
    for p in plants:
        sensor = get_sensor_by_device(p["device_id"])
        health = None
        if sensor:
            health = calculate_health_score(Plant(**p), SensorData(**sensor))
        latest_snapshot = get_latest_growth_snapshot(p["id"])
        plants_rows.append({**p, "health": health, "latest_snapshot": latest_snapshot})

    severity_counts = {"critical": 0, "warning": 0, "info": 0}
    all_alerts = []
    all_actions = []
    for p in plants:
        plant_alerts = list_recent_alerts(p["id"], limit=recent_limit)
        for a in plant_alerts:
            sev = a.get("severity", "info")
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        all_alerts.extend(plant_alerts)
        all_actions.extend(list_recent_action_logs(p["id"], limit=recent_limit))

    recent_alerts = sorted(all_alerts, key=lambda x: x.get("triggered_at", ""), reverse=True)[:recent_limit]
    recent_actions = sorted(all_actions, key=lambda x: x.get("start_time", ""), reverse=True)[:recent_limit]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "devices": devices_with_latest,
            "plants": plants_rows,
            "severity_counts": severity_counts,
            "alerts": recent_alerts,
            "actions": recent_actions,
            "recent_limit": recent_limit,
        },
    )


@app.get("/web/plants/bind", response_class=HTMLResponse)
def bind_page(request: Request):
    return templates.TemplateResponse(
        "bind.html",
        {"request": request, "plants": get_plants(), "devices": get_devices()},
    )


@app.post("/web/plants/{plant_id}/bind-device")
def bind_device_web(plant_id: str, device_id: str = Form(...)):
    bind_plant_to_device(plant_id, device_id)
    return RedirectResponse(url="/web/plants/bind", status_code=303)


@app.get("/web/devices/{device_id}/telemetry", response_class=HTMLResponse)
def device_telemetry_page(request: Request, device_id: str, limit: int = 100):
    device = next((d for d in get_devices() if d["id"] == device_id), None)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    history = list_sensor_history_by_device(device_id, limit=limit)
    return templates.TemplateResponse(
        "device_telemetry.html",
        {"request": request, "device": device, "history": history, "limit": limit},
    )


@app.get("/web/plants/{plant_id}/growth", response_class=HTMLResponse)
def plant_growth_page(request: Request, plant_id: str):
    plant = get_plant_by_id(plant_id)
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    snapshot = get_latest_growth_snapshot(plant_id)
    recent = list_growth_snapshots(plant_id, limit=5)
    return templates.TemplateResponse(
        "plant_growth.html",
        {"request": request, "plant": plant, "snapshot": snapshot, "recent": recent},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
