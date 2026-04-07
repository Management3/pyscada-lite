# Architecture

PySCADA-Lite is structured as four concentric layers. Code can call
inwards but never outwards — this is the same dependency rule used in
Clean Architecture and Hexagonal designs.

## Layers

### 1. Domain — `app/sensors/`

The pure data and behavior of a sensor:

- `Reading` is an immutable dataclass.
- `Sensor` is an abstract base class. It owns a background thread that
  invokes a callback every `interval_seconds`. It knows nothing about
  databases or HTTP.
- `TemperatureSensor`, `PressureSensor`, `VibrationSensor` implement
  `_generate_value()` with simple but realistic noise.

This layer has zero external dependencies.

### 2. Persistence — `app/storage.py`

A thin **repository** wrapper around SQLite. The rest of the application
calls methods like `insert_reading()`, `list_alerts()`, and
`acknowledge_alert()`. SQL exists in exactly one file, so the storage
backend can be swapped out (e.g. for Postgres or TimescaleDB) without
touching anything else.

The repository uses a single `threading.Lock` because both the FastAPI
request loop and the sensor background threads write to it.

### 3. Application — `app/manager.py`

The `SensorManager` is the orchestrator. It:

- holds the registry of running sensors,
- starts and stops their background loops,
- receives every fresh `Reading` via callback,
- writes the reading to storage,
- evaluates the configured thresholds,
- creates an alert when a threshold is breached.

This is the only place where domain objects, persistence, and business
rules meet. Because it knows nothing about HTTP, the entire alert engine
can be exercised with plain unit tests.

### 4. Interface — `app/api.py` and `static/index.html`

`api.py` exposes a small REST API with FastAPI. Pydantic models validate
inbound bodies and feed FastAPI's automatic OpenAPI docs at `/docs`. The
single-page dashboard polls a handful of endpoints every two seconds and
renders live charts with Chart.js.

## Data flow

```
Sensor.read()
   └── Reading
        └── SensorManager._handle_reading
             ├── Storage.insert_reading
             └── if breach:
                   └── Storage.insert_alert
```

Read path (dashboard tick):

```
HTTP GET /api/readings/latest
   └── Storage.all_latest
        └── JSON list of latest readings per sensor
```

## Concurrency model

- One background thread per sensor (daemon, joined on shutdown via the
  FastAPI lifespan handler).
- One process-wide lock guarding SQLite writes.
- The FastAPI app itself is async but the storage and manager are
  synchronous — this works because every storage operation is fast (a
  single indexed SQLite query) and the API is not high-throughput.

## Testability

Because the manager only depends on `Storage` and `Sensor`, the test
suite passes a temporary SQLite file to `Storage` and feeds hand-crafted
`Reading` objects directly into `manager._handle_reading`. There is no
need to spin up a web server, mock the network, or wait for real time to
pass.
