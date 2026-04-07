"""SQLite storage layer for readings and alerts.

A thin repository wrapper that hides SQL from the rest of the application.
Thread-safe via a lock because the FastAPI request loop and the sensor
threads both access it.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from .sensors import Reading


SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_id    TEXT    NOT NULL,
    sensor_type  TEXT    NOT NULL,
    value        REAL    NOT NULL,
    unit         TEXT    NOT NULL,
    timestamp    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_readings_sensor_time
    ON readings(sensor_id, timestamp DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_id    TEXT    NOT NULL,
    sensor_type  TEXT    NOT NULL,
    value        REAL    NOT NULL,
    unit         TEXT    NOT NULL,
    reason       TEXT    NOT NULL,
    timestamp    TEXT    NOT NULL,
    acknowledged INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_alerts_time
    ON alerts(timestamp DESC);
"""


class Storage:
    """Thread-safe SQLite repository."""

    def __init__(self, db_path: str | Path = "pyscada.db") -> None:
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(SCHEMA)

    # ---- readings -------------------------------------------------------

    def insert_reading(self, reading: Reading) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO readings (sensor_id, sensor_type, value, unit, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    reading.sensor_id,
                    reading.sensor_type,
                    reading.value,
                    reading.unit,
                    reading.timestamp.isoformat(),
                ),
            )

    def latest_readings(self, sensor_id: str, limit: int = 100) -> List[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM readings WHERE sensor_id = ? "
                "ORDER BY timestamp DESC LIMIT ?",
                (sensor_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def all_latest(self) -> List[dict]:
        """Return the most recent reading for every sensor."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.*
                FROM readings r
                INNER JOIN (
                    SELECT sensor_id, MAX(timestamp) AS max_ts
                    FROM readings GROUP BY sensor_id
                ) latest
                ON r.sensor_id = latest.sensor_id
                AND r.timestamp = latest.max_ts
                """
            ).fetchall()
        return [dict(row) for row in rows]

    # ---- alerts ---------------------------------------------------------

    def insert_alert(
        self,
        reading: Reading,
        reason: str,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO alerts "
                "(sensor_id, sensor_type, value, unit, reason, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    reading.sensor_id,
                    reading.sensor_type,
                    reading.value,
                    reading.unit,
                    reason,
                    reading.timestamp.isoformat(),
                ),
            )

    def list_alerts(self, limit: int = 50, only_active: bool = False) -> List[dict]:
        with self._lock, self._connect() as conn:
            sql = "SELECT * FROM alerts"
            if only_active:
                sql += " WHERE acknowledged = 0"
            sql += " ORDER BY timestamp DESC LIMIT ?"
            rows = conn.execute(sql, (limit,)).fetchall()
        return [dict(row) for row in rows]

    def acknowledge_alert(self, alert_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                "UPDATE alerts SET acknowledged = 1 WHERE id = ?",
                (alert_id,),
            )
            return cursor.rowcount > 0

    def clear(self) -> None:
        """Wipe everything — used in tests."""
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM readings")
            conn.execute("DELETE FROM alerts")
