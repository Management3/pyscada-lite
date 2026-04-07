"""SensorManager — orchestrates sensors, storage, and alerting.

This is the central coordinator. It owns the running sensors, hands their
readings to the storage layer, and creates alerts when thresholds are
breached. Keeping this logic out of the API layer makes the system testable
without spinning up a web server.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

from .sensors import Reading, Sensor
from .storage import Storage

logger = logging.getLogger(__name__)


class SensorManager:
    """Owns sensors and routes their readings into the storage layer."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self._sensors: Dict[str, Sensor] = {}

    # ---- registry -------------------------------------------------------

    def register(self, sensor: Sensor) -> None:
        if sensor.sensor_id in self._sensors:
            raise ValueError(f"Sensor '{sensor.sensor_id}' already registered")
        self._sensors[sensor.sensor_id] = sensor
        logger.info("Registered sensor %s (%s)", sensor.sensor_id, sensor.sensor_type)

    def get(self, sensor_id: str) -> Optional[Sensor]:
        return self._sensors.get(sensor_id)

    def list_sensors(self) -> List[dict]:
        return [
            {
                "sensor_id": s.sensor_id,
                "sensor_type": s.sensor_type,
                "unit": s.unit,
                "interval_seconds": s.interval_seconds,
                "min_threshold": s.min_threshold,
                "max_threshold": s.max_threshold,
            }
            for s in self._sensors.values()
        ]

    # ---- lifecycle ------------------------------------------------------

    def start_all(self) -> None:
        for sensor in self._sensors.values():
            sensor.start(self._handle_reading)
        logger.info("Started %d sensor(s)", len(self._sensors))

    def stop_all(self) -> None:
        for sensor in self._sensors.values():
            sensor.stop()
        logger.info("Stopped all sensors")

    # ---- threshold updates ---------------------------------------------

    def update_thresholds(
        self,
        sensor_id: str,
        min_threshold: Optional[float] = None,
        max_threshold: Optional[float] = None,
    ) -> Sensor:
        sensor = self._sensors.get(sensor_id)
        if sensor is None:
            raise KeyError(sensor_id)
        if min_threshold is not None:
            sensor.min_threshold = min_threshold
        if max_threshold is not None:
            sensor.max_threshold = max_threshold
        logger.info(
            "Updated thresholds for %s: min=%s max=%s",
            sensor_id, sensor.min_threshold, sensor.max_threshold,
        )
        return sensor

    # ---- internal -------------------------------------------------------

    def _handle_reading(self, reading: Reading) -> None:
        """Callback invoked by every sensor on a fresh reading."""
        self.storage.insert_reading(reading)
        sensor = self._sensors.get(reading.sensor_id)
        if sensor and sensor.is_out_of_range(reading.value):
            reason = self._describe_breach(sensor, reading.value)
            self.storage.insert_alert(reading, reason)
            logger.warning(
                "ALERT %s=%s%s — %s",
                reading.sensor_id, reading.value, reading.unit, reason,
            )

    @staticmethod
    def _describe_breach(sensor: Sensor, value: float) -> str:
        if sensor.max_threshold is not None and value > sensor.max_threshold:
            return f"value {value} above max {sensor.max_threshold}"
        if sensor.min_threshold is not None and value < sensor.min_threshold:
            return f"value {value} below min {sensor.min_threshold}"
        return "out of range"
