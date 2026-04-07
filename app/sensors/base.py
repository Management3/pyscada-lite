"""Abstract base class for all simulated sensors."""
from __future__ import annotations

import random
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional


@dataclass
class Reading:
    """A single timestamped sensor reading."""
    sensor_id: str
    sensor_type: str
    value: float
    unit: str
    timestamp: datetime


class Sensor(ABC):
    """Abstract base class for an industrial sensor.

    Subclasses implement `_generate_value()` to produce a realistic reading.
    The sensor runs on a background thread and pushes readings to a callback.
    """

    def __init__(
        self,
        sensor_id: str,
        unit: str,
        interval_seconds: float = 1.0,
        min_threshold: Optional[float] = None,
        max_threshold: Optional[float] = None,
    ) -> None:
        self.sensor_id = sensor_id
        self.unit = unit
        self.interval_seconds = interval_seconds
        self.min_threshold = min_threshold
        self.max_threshold = max_threshold
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._on_reading: Optional[Callable[[Reading], None]] = None

    @property
    @abstractmethod
    def sensor_type(self) -> str:
        """Human-readable sensor type, e.g. 'temperature'."""

    @abstractmethod
    def _generate_value(self) -> float:
        """Produce the next simulated reading value."""

    def is_out_of_range(self, value: float) -> bool:
        """Return True if the value breaches a configured threshold."""
        if self.min_threshold is not None and value < self.min_threshold:
            return True
        if self.max_threshold is not None and value > self.max_threshold:
            return True
        return False

    def read(self) -> Reading:
        """Take a single reading immediately."""
        return Reading(
            sensor_id=self.sensor_id,
            sensor_type=self.sensor_type,
            value=round(self._generate_value(), 3),
            unit=self.unit,
            timestamp=datetime.now(timezone.utc),
        )

    def start(self, on_reading: Callable[[Reading], None]) -> None:
        """Start the background reading loop."""
        if self._thread and self._thread.is_alive():
            return
        self._on_reading = on_reading
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the background reading loop."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            reading = self.read()
            if self._on_reading is not None:
                self._on_reading(reading)
            self._stop_event.wait(self.interval_seconds)
