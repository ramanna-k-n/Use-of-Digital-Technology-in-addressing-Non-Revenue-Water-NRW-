# SmartNRW — System Architecture Specification (v1 Baseline to v2 Target)

**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Document:** `docs/ARCHITECTURE.md`  
**Purpose:** Comprehensive architecture specification detailing subsystem boundaries, data flow pipelines, hardware/simulation interfaces, and container topologies.  
**Status:** FROZEN BASELINE & TARGET BLUEPRINT  

---

## 1. High-Level System Architecture

SmartNRW bridges physical water-network mechanics, industrial IoT telemetry, deterministic water-accounting math, and machine learning into a unified operational console.

```
                          SMARTNRW v2 PLATFORM
                                    │
       ┌────────────────────────────┼────────────────────────────┐
       │                            │                            │
       ▼                            ▼                            ▼
  USER & RBAC                  HYDRAULICS                     DEVICES
       │                            │                            │
 Admin / Engineer             EPANET Model                 ESP32 Gateway
 Operator / Viewer            Pipes / Junctions            Wokwi Circuit
       │                      Pumps / Valves / Tanks       Physical Sensors
       │                            │                      OLED / WiFi / NVS
       │                            │                            │
       └────────────────────────────┼────────────────────────────┘
                                    ▼
                         SIMULATION CONTROLLER
                                    │
                       Sensor Mapping & Normalization
                                    │
                                    ▼
                         FASTAPI APPLICATION TIER
                                    │
              ┌─────────────────────┼─────────────────────┐
              ▼                     ▼                     ▼
         PostgreSQL               Redis                 Worker
     Persistent Schema       Cache & Rate Limiting   Batch Engine
              │                     │                     │
              └─────────────────────┼─────────────────────┘
                                    ▼
                         NRW CALCULATION ENGINE
                         (Trapezoidal Integration)
                                    │
                                    ▼
                          AI ANOMALY DETECTION
                           (Isolation Forest)
                                    │
                                    ▼
                             ALERTS & DISPATCH
                                    │
                                    ▼
                       WEBSOCKET BROADCAST LAYER
                         (Redis Pub/Sub Stream)
                                    │
                                    ▼
                           NEXT.JS 16 WEBAPP
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         ▼                          ▼                          ▼
    OPERATIONS                  ANALYTICS                  3D NETWORK
     CONSOLE                     REPORTS                    Three.js
 (Role-Aware UI)             (Audit & NRW)             (Dynamic Particles)
```

---

## 2. Subsystem Breakdown

### 2.1 Hydraulic Modeling & Simulation Tier (v2 Target)
- **Engine:** EPANET 2.2 hydraulic solver (via Python bindings / `epanettools` / `wntr`).
- **Network Layout:** Municipal District Metering Area (DMA) comprising:
  - 1 source reservoir / water supply source.
  - 1 booster pump station with variable speed/head curves.
  - Primary distribution trunk lines and branch loops.
  - 3 pressure management zones (Zone A, Zone B, Zone C).
  - 12–20 junction nodes with distinct customer demand patterns.
  - 4–8 isolation and pressure reducing valves (PRVs).
  - 6–10 virtual sensor tapping points (Flow Inlets, Flow Outlets, Pressure Transducers).
- **Dynamic Scenarios:**
  - `normal`: Standard diurnal curve with low night flow.
  - `leak`: Pipe fissure injecting continuous outflow, causing local pressure loss and high night flow.
  - `pressure_drop`: Upstream supply impairment.
  - `valve_closed`: Deliberate or accidental isolation.
  - `pump_failure`: Loss of pressure boost across zones.

### 2.2 Simulation Controller Tier
The controller drives time-step advancement, translates hydraulic outputs into sensor telemetry, and acts as the bridge to IoT ingestion:
```
  [Scenario Clock]
         │
         ▼
  [EPANET Step] ──> Flows (L/min) & Pressures (bar)
         │
         ▼
  [Sensor Mapper] ──> Map EPANET Pipe/Junction IDs to UUID Sensors
         │
         ▼
  [Hardware Emulator / Wokwi ESP32]
         │ (HTTP POST with Device-Key)
         ▼
  [FastAPI /api/v1/readings/batch]
```

### 2.3 Hardware & Electronics Simulation Tier
1. **ESP32 Firmware (`hardware/firmware/smartnrw_gateway/`):**
   - Written in C++ for Espressif ESP32.
   - Non-volatile storage (NVS) Preferences for reboot-safe sequence counters.
   - Interrupt-driven pulse measurement for Hall-effect flow sensors (YF-S201).
   - Analog ADC sampling for piezoresistive pressure transducers (0–1.2 MPa).
   - Local ring buffer holding telemetry during WiFi/uplink disconnection.
   - Batch HTTP/HTTPS client sending JSON payloads with SHA-256 device key.
2. **Wokwi Electronic Simulation (v2 Target):**
   - Simulates ESP32-WROOM-32, 128x64 I2C OLED display, potentiometer for analog pressure simulation, pushbuttons for leak injection/reset, and status LEDs.
3. **Software Hardware Emulator (`tools/hardware_emulator/`):**
   - Python-based test harness that runs without hardware dependencies.
   - Exercises real HTTP ingestion, network outage buffering, recovery flushes, and invalid data rejection.

### 2.4 FastAPI Application & Processing Tier
- **Framework:** FastAPI with asynchronous ASGI execution (`uvicorn`).
- **Database Access:** SQLAlchemy 2.0 with `asyncpg` connection pooling.
- **Cache & Rate Limiting:** Redis 7 with sliding-window algorithms for IP login protection and device key throttling.
- **Telemetry Ingestion:**
  - Endpoint: `POST /api/v1/readings/batch`
  - Validates timestamps against server clock drift.
  - Normalizes units (`L/s`, `m3/h` $\rightarrow$ `L/min`; `kPa`, `psi` $\rightarrow$ `bar`).
  - Enforces physical plausible bounds ($0 \le Q \le 50,000\text{ L/min}$; $0 \le P \le 25\text{ bar}$).
  - Enforces per-device idempotency on `client_reading_id`.
  - Flags faulted sensors on out-of-range readings and recovers after 3 consecutive valid samples.

### 2.5 Deterministic NRW Engine & AI Anomaly Detection
- **NRW Math:** Numerical integration of inlet flow time series using the trapezoidal rule:
  $$V_{\text{in}} = \sum_{i=1}^{n-1} \left(\frac{Q_i + Q_{i+1}}{2}\right) \Delta t_i$$
  $$\text{NRW Volume} = V_{\text{in}} - V_{\text{billed}}$$
  $$\text{NRW \%} = \left(\frac{\text{NRW Volume}}{V_{\text{in}}}\right) \times 100$$
- **AI Anomaly Model:**
  - Isolation Forest trained on 4 domain features:
    1. `nrw_percentage`
    2. `night_flow_ratio` (02:00–04:00 flow / daytime flow)
    3. `pressure_bar`
    4. `nrw_deviation_from_rolling` (rolling 7-day average, strictly excluding current sample)
  - Scores anomalies and emits severity rankings: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- **Worker Process:** Decoupled background service (`app/workers/worker.py`) running periodic poll loops with Redis heartbeats (`worker:last_heartbeat`).

### 2.6 Live Telemetry & WebSocket Event Layer (v2 Target)
- Redis Pub/Sub channel `telemetry:events` broadcasting:
  - `READING_INGESTED`
  - `NRW_CALCULATED`
  - `ANOMALY_DETECTED`
  - `ALERT_TRIGGERED`
  - `SENSOR_FAULTED`
  - `SIMULATION_STEP`
- FastAPI WebSocket endpoint `/ws/live` pushing JSON events to subscribed frontend clients.

### 2.7 Frontend & 3D Visualization Tier
- **Framework:** Next.js 16 (App Router), React 18, TypeScript, Tailwind CSS.
- **Design System:** Water Utility Operations Console with IBM Plex Sans (interface) and IBM Plex Mono (telemetry).
- **3D Network Scene (Three.js / React Three Fiber):**
  - Coordinates mapped from EPANET nodes $(X, Y, Z)$.
  - Pipes rendered as 3D cylinders with color-coded hydraulic states (normal, warning, burst).
  - Dynamic particle flow where particle velocity directly reflects physical flow rate $Q$.
  - Interactive click handlers inspecting pipe pressure, flow, and associated alerts.

---

## 3. Container & Deployment Topology

```
                  [ PUBLIC / LOCAL CLIENT ]
                             │
                             ▼ (Port 80)
                   [ NGINX Reverse Proxy ]
                             │
            ┌────────────────┴────────────────┐
            ▼                                 ▼
   [ Next.js Web:3000 ]             [ FastAPI API:8000 ]
                                              │
                      ┌───────────────────────┼───────────────────────┐
                      ▼                       ▼                       ▼
            [ PostgreSQL 16:5432 ]    [ Redis 7:6379 ]      [ Worker Process ]
```

- **Dev Profile:** `docker-compose.yml` + `docker-compose.override.yml` exposing ports 3000, 8000, 5432, 6379 directly to host.
- **Prod Profile:** `docker-compose.yml` + `docker-compose.prod.yml` exposing only Port 80 via NGINX with internal private Docker networking.
