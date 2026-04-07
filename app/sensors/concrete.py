"""Concrete sensor implementations.

Each sensor produces realistic noisy readings around a baseline. They are
intentionally simple but encapsulate domain logic so they can be tested and
swapped independently.
"""
from __future__ import annotations

import math
import random
import time

from .base import Sensor


class TemperatureSensor(Sensor):
    """Simulated temperature sensor (degrees Celsius).

    Produces a slow sine wave around a baseline plus random noise to mimic a
    process value such as a reactor coolant loop.
    """

    def __init__(self, sensor_id: str, baseline: float = 75.0, **kwargs) -> None:
        super().__init__(sensor_id=sensor_id, unit="°C", **kwargs)
        self.baseline = baseline
        self._t0 = time.time()

    @property
    def sensor_type(self) -> str:
        return "temperature"

    def _generate_value(self) -> float:
        elapsed = time.time() - self._t0
        wave = 3.0 * math.sin(elapsed / 30.0)
        noise = random.gauss(0, 0.4)
        return self.baseline + wave + noise


class PressureSensor(Sensor):
    """Simulated pressure sensor (bar)."""

    def __init__(self, sensor_id: str, baseline: float = 4.0, **kwargs) -> None:
        super().__init__(sensor_id=sensor_id, unit="bar", **kwargs)
        self.baseline = baseline

    @property
    def sensor_type(self) -> str:
        return "pressure"

    def _generate_value(self) -> float:
        # Occasional small spike to make alerts realistic
        spike = random.uniform(0.5, 1.2) if random.random() < 0.02 else 0.0
        return self.baseline + random.gauss(0, 0.15) + spike


class VibrationSensor(Sensor):
    """Simulated vibration sensor (mm/s RMS)."""

    def __init__(self, sensor_id: str, baseline: float = 2.5, **kwargs) -> None:
        super().__init__(sensor_id=sensor_id, unit="mm/s", **kwargs)
        self.baseline = baseline

    @property
    def sensor_type(self) -> str:
        return "vibration"

    def _generate_value(self) -> float:
        return max(0.0, self.baseline + random.gauss(0, 0.6))


SENSOR_TYPES = {
    "temperature": TemperatureSensor,
    "pressure": PressureSensor,
    "vibration": VibrationSensor,
}
