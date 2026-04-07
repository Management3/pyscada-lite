# PySCADA-Lite

**A lightweight industrial sensor monitoring & alerting system.**

PySCADA-Lite is a self-contained Python application that simulates an
industrial process — temperature, pressure, and vibration sensors running on
background threads — and exposes their readings through a REST API and a
live web dashboard. When a sensor breaches a configured threshold, the
system raises an alert that operators can acknowledge.

It is intentionally small but follows the same architectural principles as
production SCADA systems: clean separation between data acquisition,
storage, business logic, and presentation.

---

## Why this project

I previously worked as a SCADA Engineer at Adamus Resources Limited and as
an Automation Engineer at Golden Star Resources Ltd., where I designed and
configured PLC and SCADA systems for industrial monitoring. PySCADA-Lite
distills that experience into a small, modern, fully software-driven
prototype that I can extend and reason about.

---

## Features

- **Three simulated sensors** (temperature, pressure, vibration) with
  realistic noisy signals generated on background threads.
- **YAML configuration** — add, remove, or retune sensors by editing
  `sensors.yaml`, no code changes required.
- **SQLite persistence** for readings and alerts via a thin, thread-safe
  repository layer.
- **Configurable thresholds** per sensor — updatable at runtime via the API.
- **Alert engine** that records every threshold breach with a
  human-readable reason and supports acknowledgement.
- **REST API** built with FastAPI, with auto-generated OpenAPI docs at
  `/docs`.
- **Live dashboard** (single HTML page, Chart.js via CDN) that polls the
  API every 2 seconds and shows current values, history charts, and a
  rolling alert feed.
- **Unit tests** with pytest covering storage, threshold logic, and alert
  routing.
- **Dockerfile** for one-command deployment.

---

## Architecture

```
+--------------------+         +------------------+
|  Sensor (thread)   |         |  Sensor (thread) |   ... N sensors
|  TemperatureSensor |         |  PressureSensor  |
+---------+----------+         +---------+--------+
          |                              |
          |  Reading callback            |
          v                              v
              +---------------------+
              |   SensorManager     |  <-- routes readings, evaluates
              |   (alert engine)    |      thresholds, raises alerts
              +----------+----------+
                         |
                         v
              +---------------------+
              |       Storage       |  <-- SQLite (readings + alerts)
              +----------+----------+
                         |
                         v
              +---------------------+
              |    FastAPI app      |  <-- /api/* endpoints
              +----------+----------+
                         |
                         v
              +---------------------+
              |   HTML dashboard    |  <-- polls every 2s, Chart.js
              +---------------------+
```

The design follows the **dependency rule**: outer layers (API, dashboard)
depend on inner layers (manager, sensors, storage), never the other way
round. This is the same pattern used in clean architecture / hexagonal
designs and makes every layer independently testable.

See `docs/architecture.md` for a longer explanation of the design choices.

---

## Quick start

### Local (Python 3.11+)

```bash
git clone <this-repo>
cd pyscada-lite
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Then open <http://localhost:8000> for the dashboard or
<http://localhost:8000/docs> for the interactive API docs.

### Docker

```bash
docker build -t pyscada-lite .
docker run -p 8000:8000 pyscada-lite
```

### Run the tests

```bash
pytest -q
```

---

## API reference

| Method | Path                                  | Description                              |
|--------|---------------------------------------|------------------------------------------|
| GET    | `/api/sensors`                        | List registered sensors and thresholds   |
| GET    | `/api/sensors/{id}/readings?limit=60` | Recent readings for one sensor           |
| GET    | `/api/readings/latest`                | Latest reading for every sensor          |
| GET    | `/api/alerts?limit=50&only_active=…`  | Recent alerts                            |
| POST   | `/api/alerts/{id}/ack`                | Acknowledge an alert                     |
| POST   | `/api/sensors/{id}/threshold`         | Update min / max thresholds at runtime   |

Example — update a threshold:

```bash
curl -X POST http://localhost:8000/api/sensors/reactor-temp-01/threshold \
  -H "Content-Type: application/json" \
  -d '{"min_threshold": 65, "max_threshold": 82}'
```

---

## Project layout

```
pyscada-lite/
├── app/
│   ├── __init__.py
│   ├── main.py            # entry point — runs uvicorn
│   ├── api.py             # FastAPI app and routes
│   ├── manager.py         # SensorManager — orchestration + alert engine
│   ├── storage.py         # SQLite repository
│   └── sensors/
│       ├── __init__.py
│       ├── base.py        # abstract Sensor + Reading dataclass
│       └── concrete.py    # TemperatureSensor, PressureSensor, VibrationSensor
├── static/
│   └── index.html         # dashboard (Chart.js)
├── tests/
│   └── test_pyscada.py
├── docs/
│   └── architecture.md
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Design choices

- **Background threads, not async I/O.** Each sensor is independent and
  CPU-light, which makes Python's `threading` a clean fit. Switching to
  `asyncio` would not change the public API.
- **SQLite, not Postgres.** Zero-config and perfect for a local prototype.
  The repository is the only place SQL exists, so swapping to Postgres is a
  one-file change.
- **Polling dashboard.** WebSockets would be more elegant but doubled the
  code surface. A 2-second polling loop is plenty for a prototype and keeps
  the frontend dependency-free.
- **Pydantic for request bodies.** Free input validation and OpenAPI docs.

---

## What I would add next

- WebSocket push for sub-second dashboard updates
- Persistent threshold configuration in the database
- Authentication on write endpoints
- Prometheus `/metrics` endpoint
- Real sensor adapters (Modbus / OPC UA) behind the same `Sensor` interface

---

## Author

**Mensah Ishmael Epaha** — Software Development student at Saxion
University of Applied Sciences. Background in Computer Engineering and
industrial automation (SCADA / PLC). Built as part of my application
portfolio.

GitHub: <https://github.com/Management3/Management3>
