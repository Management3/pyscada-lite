"""FastAPI application — REST API + dashboard.

Endpoints:
    GET  /                          — dashboard HTML
    GET  /api/sensors                — list registered sensors
    GET  /api/sensors/{id}/readings  — recent readings for one sensor
    GET  /api/readings/latest        — latest reading per sensor
    GET  /api/alerts                 — recent alerts
    POST /api/alerts/{id}/ack        — acknowledge an alert
    POST /api/sensors/{id}/threshold — update min/max threshold
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .manager import SensorManager
from .sensors import SENSOR_TYPES
from .storage import Storage


# ---------- pydantic schemas -------------------------------------------------


class ThresholdUpdate(BaseModel):
    min_threshold: Optional[float] = Field(default=None)
    max_threshold: Optional[float] = Field(default=None)


# ---------- application factory ---------------------------------------------


def build_manager_from_config(storage: Storage, config_path: Path) -> SensorManager:
    """Build a SensorManager from a YAML config file.

    The config file lists sensors by type and parameters; this lets you add
    or retune sensors without touching the code.
    """
    manager = SensorManager(storage)
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    for entry in config.get("sensors", []):
        sensor_type = entry.pop("type")
        sensor_id = entry.pop("id")
        cls = SENSOR_TYPES.get(sensor_type)
        if cls is None:
            raise ValueError(f"Unknown sensor type '{sensor_type}' for {sensor_id}")
        manager.register(cls(sensor_id=sensor_id, **entry))

    return manager


def create_app(
    db_path: str = "pyscada.db",
    config_path: str | Path = "sensors.yaml",
) -> FastAPI:
    storage = Storage(db_path)
    manager = build_manager_from_config(storage, Path(config_path))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        manager.start_all()
        yield
        manager.stop_all()

    app = FastAPI(
        title="PySCADA-Lite",
        description="Lightweight industrial sensor monitoring & alerting system.",
        version="1.0.0",
        lifespan=lifespan,
    )

    static_dir = Path(__file__).parent.parent / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    # ---- routes ---------------------------------------------------------

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(static_dir / "index.html")

    @app.get("/api/sensors")
    def list_sensors():
        return manager.list_sensors()

    @app.get("/api/sensors/{sensor_id}/readings")
    def sensor_readings(sensor_id: str, limit: int = 60):
        if manager.get(sensor_id) is None:
            raise HTTPException(404, f"Unknown sensor '{sensor_id}'")
        return storage.latest_readings(sensor_id, limit=limit)

    @app.get("/api/readings/latest")
    def latest_readings():
        return storage.all_latest()

    @app.get("/api/alerts")
    def list_alerts(limit: int = 50, only_active: bool = False):
        return storage.list_alerts(limit=limit, only_active=only_active)

    @app.post("/api/alerts/{alert_id}/ack")
    def acknowledge_alert(alert_id: int):
        if not storage.acknowledge_alert(alert_id):
            raise HTTPException(404, f"Alert {alert_id} not found")
        return {"acknowledged": alert_id}

    @app.post("/api/sensors/{sensor_id}/threshold")
    def update_threshold(sensor_id: str, body: ThresholdUpdate):
        try:
            sensor = manager.update_thresholds(
                sensor_id,
                min_threshold=body.min_threshold,
                max_threshold=body.max_threshold,
            )
        except KeyError:
            raise HTTPException(404, f"Unknown sensor '{sensor_id}'")
        return {
            "sensor_id": sensor.sensor_id,
            "min_threshold": sensor.min_threshold,
            "max_threshold": sensor.max_threshold,
        }

    return app


app = create_app()
