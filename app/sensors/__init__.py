"""Sensor package — base class plus concrete simulated sensors."""
from .base import Reading, Sensor
from .concrete import (
    SENSOR_TYPES,
    PressureSensor,
    TemperatureSensor,
    VibrationSensor,
)

__all__ = [
    "Reading",
    "Sensor",
    "TemperatureSensor",
    "PressureSensor",
    "VibrationSensor",
    "SENSOR_TYPES",
]
