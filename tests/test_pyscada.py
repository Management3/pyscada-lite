"""Unit tests for storage and sensor manager."""
from __future__ import annotations

import os
import tempfile

import pytest

from app.manager import SensorManager
from app.sensors import PressureSensor, Reading, TemperatureSensor
from app.storage import Storage
from datetime import datetime, timezone


@pytest.fixture()
def storage():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    s = Storage(path)
    yield s
    os.unlink(path)


def make_reading(sensor_id="t1", value=20.0):
    return Reading(
        sensor_id=sensor_id,
        sensor_type="temperature",
        value=value,
        unit="°C",
        timestamp=datetime.now(timezone.utc),
    )


def test_storage_insert_and_fetch(storage):
    r = make_reading(value=42.0)
    storage.insert_reading(r)
    rows = storage.latest_readings("t1")
    assert len(rows) == 1
    assert rows[0]["value"] == 42.0
    assert rows[0]["sensor_id"] == "t1"


def test_storage_alert_acknowledge(storage):
    r = make_reading(value=99.0)
    storage.insert_alert(r, "value 99 above max 80")
    alerts = storage.list_alerts()
    assert len(alerts) == 1
    assert alerts[0]["acknowledged"] == 0

    assert storage.acknowledge_alert(alerts[0]["id"]) is True
    active = storage.list_alerts(only_active=True)
    assert active == []


def test_sensor_threshold_breach():
    sensor = TemperatureSensor("t1", baseline=75.0, max_threshold=80.0, min_threshold=60.0)
    assert sensor.is_out_of_range(95.0) is True
    assert sensor.is_out_of_range(50.0) is True
    assert sensor.is_out_of_range(75.0) is False


def test_manager_creates_alert_on_breach(storage):
    manager = SensorManager(storage)
    sensor = PressureSensor("p1", baseline=4.0, max_threshold=5.0)
    manager.register(sensor)

    breach = Reading(
        sensor_id="p1",
        sensor_type="pressure",
        value=9.9,
        unit="bar",
        timestamp=datetime.now(timezone.utc),
    )
    manager._handle_reading(breach)

    alerts = storage.list_alerts()
    assert len(alerts) == 1
    assert "above max" in alerts[0]["reason"]


def test_manager_rejects_duplicate_sensor(storage):
    manager = SensorManager(storage)
    manager.register(TemperatureSensor("t1"))
    with pytest.raises(ValueError):
        manager.register(TemperatureSensor("t1"))


def test_manager_update_thresholds(storage):
    manager = SensorManager(storage)
    manager.register(PressureSensor("p1", max_threshold=5.0))
    sensor = manager.update_thresholds("p1", min_threshold=2.0, max_threshold=6.0)
    assert sensor.min_threshold == 2.0
    assert sensor.max_threshold == 6.0
