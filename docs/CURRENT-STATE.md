# SmartNRW v2 — Phase 1: Current State Baseline Audit

**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Document:** `docs/CURRENT-STATE.md`  
**Purpose:** Authoritative freeze-and-audit baseline of the existing SmartNRW software foundation before implementing v2 modules (Auth/RBAC, EPANET hydraulic simulation, Wokwi IoT electronics, WebSocket live telemetry, and Three.js 3D water network).  
**Baseline Date:** September 2026  
**Status:** FROZEN BASELINE AUDITED  

---

## 1. Executive Summary

SmartNRW currently possesses a **fully functional, verified software foundation**. It is not a greenfield idea or a mock dashboard; it has an active FastAPI backend, PostgreSQL 16 persistence with Alembic migrations, Redis 7 caching and rate limiting, a decoupled background worker, scikit-learn Isolation Forest ML inference, Next.js 16 App Router web frontend, compiled ESP32 C++ gateway firmware, a verified Python software hardware emulator, and a 95-test automated backend test suite.

The purpose of this audit is to freeze this working baseline and document the exact status of every component according to five standard evaluation states:
- **`IMPLEMENTED`**: Code is written, structurally complete, and integrated into runtime.
- **`TESTED`**: Validated by automated tests (`pytest`) against isolated PostgreSQL and Redis instances.
- **`PARTIALLY TESTED`**: Tested in software or through local emulation, but lacking physical or long-term operational validation.
- **`UNVERIFIED`**: Implemented in code/firmware, but not executed on target physical hardware or production cloud.
- **`FUTURE`**: Identified for SmartNRW v2 (EPANET hydraulic model, Wokwi circuit, WebSockets, Three.js 3D console, multi-user signup/RBAC).

---

## 2. Complete Component Inventory & Status Matrix

| Subsystem / Component | Current Implementation | Status | Evidence / Location in Codebase |
| :--- | :--- | :---: | :--- |
| **Backend REST API** | FastAPI 0.141, async SQLAlchemy 2.0, Uvicorn | `IMPLEMENTED` / `TESTED` | [`apps/api/app/main.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/main.py); 32 OpenAPI routes |
| **Relational Database** | PostgreSQL 16, asyncpg driver, Alembic | `IMPLEMENTED` / `TESTED` | [`apps/api/app/models/`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/models/); 11 tables |
| **Coordination & Cache** | Redis 7, redis-py async | `IMPLEMENTED` / `TESTED` | [`apps/api/app/core/rate_limit.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/core/rate_limit.py); login limiter, heartbeats |
| **NRW Engine** | Trapezoidal numerical integration of flow rates | `IMPLEMENTED` / `TESTED` | [`apps/api/app/services/nrw_service.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/services/nrw_service.py); verified 19.5k L vs 15k L |
| **AI Anomaly Detector** | scikit-learn Isolation Forest, 4 features | `IMPLEMENTED` / `TESTED` | [`ml/models/anomaly_model.joblib`](file:///c:/Users/harsh/Downloads/smart-nrw/ml/models/anomaly_model.joblib), [`app/services/ai_service.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/services/ai_service.py) |
| **AI Synthetic Evaluation** | 60 zones, 180 days, 10,800 records, held-out | `IMPLEMENTED` / `TESTED` | [`ml/training/train_model.py`](file:///c:/Users/harsh/Downloads/smart-nrw/ml/training/train_model.py); F1: 0.9238 (informed), 0.7236 (5%) |
| **Device/IoT Ingestion API** | `/api/v1/readings/batch`, unit normalization | `IMPLEMENTED` / `TESTED` | [`apps/api/app/api/routes_hardware.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/api/routes_hardware.py), [`services/hardware_service.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/services/hardware_service.py) |
| **Device Authentication** | SHA-256 hashed 256-bit API keys, one-time reveal | `IMPLEMENTED` / `TESTED` | [`apps/api/app/api/routes_devices.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/api/routes_devices.py); revocable by admin |
| **Sensor Fault Handling** | Plausible bounds checks, 3-reading recovery | `IMPLEMENTED` / `TESTED` | `is_faulted`, `consecutive_clean_readings` in [`models/sensor.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/models/sensor.py) |
| **Software Hardware Emulator** | Python script testing real HTTP REST endpoints | `IMPLEMENTED` / `PARTIALLY TESTED` | [`tools/hardware_emulator/gateway_emulator.py`](file:///c:/Users/harsh/Downloads/smart-nrw/tools/hardware_emulator/gateway_emulator.py); 24 valid, 1 rejected |
| **ESP32 Gateway Firmware** | C++ Arduino/ESP-IDF sketch with WiFi, NTP, NVS | `IMPLEMENTED` / `UNVERIFIED` | [`hardware/firmware/smartnrw_gateway/smartnrw_gateway.ino`](file:///c:/Users/harsh/Downloads/smart-nrw/hardware/firmware/smartnrw_gateway/smartnrw_gateway.ino); compiles clean |
| **Physical ESP32 / Sensors** | Physical hardware breadboard / flow / pressure | `UNVERIFIED` | No physical board flashed; no hydraulic bench test |
| **User Authentication** | JWT access tokens (30m), Argon2 hashing | `IMPLEMENTED` / `PARTIALLY TESTED` | [`apps/api/app/core/security.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/core/security.py); localStorage storage |
| **User Management & RBAC** | Admin, Engineer, Viewer roles (Admin registration) | `PARTIALLY TESTED` | No public signup, no password reset, no admin UI |
| **Operator Role** | Operational monitoring and field dispatch | `FUTURE` | Planned for Phase 2 |
| **Audit Logging** | Relational `audit_logs` table | `IMPLEMENTED` / `PARTIALLY TESTED` | Logs logins and user creation; needs expanded events |
| **Background Worker** | Decoupled worker process with Redis heartbeats | `IMPLEMENTED` / `TESTED` | [`apps/api/app/workers/worker.py`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/app/workers/worker.py); checked via `/health/full` |
| **Web Dashboard** | Next.js 16.3.4, React 18, TypeScript, Tailwind | `IMPLEMENTED` / `TESTED` | [`apps/web/`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/web/); 11 routes build clean, Recharts |
| **Live Telemetry (WebSockets)** | Event push from backend to client UI | `FUTURE` | Polling currently used; WebSocket planned Phase 6 |
| **EPANET Hydraulic Model** | Network topology (.inp), dynamic pressures/flows | `FUTURE` | Planned Phase 3 & 4 |
| **Simulation Controller** | Scenario manager, clock, sensor mapping | `FUTURE` | Planned Phase 5 |
| **Wokwi IoT Circuit** | ESP32, OLED, buzzer, virtual sensors in Wokwi | `FUTURE` | Planned Phase 6 |
| **Three.js 3D Water Network** | 3D pipes, animated flow particles, interactive nodes | `FUTURE` | Planned Phase 8 |
| **Automated Test Suite** | 95 pytest tests across 10 test modules | `IMPLEMENTED` / `TESTED` | [`apps/api/tests/`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/tests/); 95 collected / passing |

---

## 3. Detailed Subsystem Audit

### 3.1 Backend Architecture & API Routes
The backend runs FastAPI on Python 3.12/3.13. Route modules are organized under `apps/api/app/api/`:
- `routes_auth.py`: `/auth/login`, `/auth/register` (admin only), `/auth/me`
- `routes_zones.py`: `GET /zones`, `GET /zones/{id}/sensors`, `POST /zones/{id}/sensors`
- `routes_readings.py`: `POST /readings/water`, `POST /readings/consumption`
- `routes_nrw.py`: `POST /nrw/calculate`, `GET /nrw/{zone_id}`
- `routes_ai.py`: `POST /ai/predict/{nrw_record_id}`, `GET /ai/predictions/{zone_id}`
- `routes_data_sources.py`: `POST /data-sources/simulate/{zone_id}`, `POST /data-sources/demo/{zone_id}`, `POST /data-sources/import-csv`
- `routes_alerts.py`: `GET /alerts/{zone_id}`, `POST /alerts/{alert_id}/transition`
- `routes_maintenance.py`: `POST /maintenance`, `GET /maintenance/{zone_id}`, `POST /maintenance/{task_id}/transition`
- `routes_worker.py`: `POST /worker/run-once`
- `routes_devices.py`: `GET /api/v1/devices`, `POST /api/v1/devices/register`, `GET /api/v1/devices/{id}`, `POST /api/v1/devices/{id}/revoke`, `POST /api/v1/devices/{id}/test-connection`, `POST /api/v1/devices/heartbeat`
- `routes_hardware.py`: `POST /api/v1/readings/batch`
- `main.py`: `GET /`, `GET /health`, `GET /health/db`, `GET /health/full`, `GET /admin/ping`

### 3.2 Database Schema & Models
The 11 relational tables defined in `apps/api/app/models/` are:
1. `water_zones`: Zone definitions (`id`, `name`, `code`, `description`, `created_at`)
2. `sensors`: Sensor telemetry anchors (`id`, `zone_id`, `sensor_type`, `serial_number`, `is_active`, `is_simulated`, `is_faulted`, `last_fault_reason`, `last_fault_at`, `consecutive_clean_readings`)
3. `devices`: Physical/emulated gateways (`id`, `device_id`, `name`, `zone_id`, `manufacturer`, `model`, `firmware_version`, `protocol`, `status`, `api_key_hash`, `last_heartbeat_at`)
4. `water_readings`: Inlet/outlet flow and pressure time-series (`id`, `sensor_id`, `device_id`, `client_reading_id`, `value`, `unit`, `raw_value`, `raw_unit`, `source`, `data_quality_flag`, `recorded_at`)
5. `consumption_readings`: Customer meter readings (`id`, `zone_id`, `consumer_reference`, `volume_liters`, `is_billed`, `sensor_id`, `device_id`, `client_reading_id`, `source`, `recorded_at`)
6. `nrw_records`: Calculated water balances (`id`, `zone_id`, `period_start`, `period_end`, `input_volume_liters`, `billed_consumption_liters`, `nrw_volume_liters`, `nrw_percentage`, `data_quality_flag`)
7. `ai_predictions`: Anomaly risk scores (`id`, `zone_id`, `nrw_record_id`, `anomaly`, `risk_score`, `severity`, `reasons`, `model_version`)
8. `alerts`: Operational alerts (`id`, `zone_id`, `prediction_id`, `severity`, `message`, `status`, `created_at`, `resolved_at`)
9. `maintenance_records`: Maintenance work orders (`id`, `zone_id`, `alert_id`, `description`, `status`, `assigned_to`, `created_at`, `completed_at`)
10. `users`: Credentials and roles (`id`, `email`, `hashed_password`, `full_name`, `role`, `is_active`, `created_at`)
11. `audit_logs`: Operational trail (`id`, `user_id`, `action`, `entity_type`, `entity_id`, `details`, `ip_address`, `created_at`)

### 3.3 Machine Learning Pipeline
- **Algorithm:** scikit-learn Isolation Forest (`n_estimators=100`, `random_state=42`)
- **Features (4):**
  1. `nrw_percentage`: Direct loss ratio from trapezoidal water balance.
  2. `night_flow_ratio`: Minimum night flow (02:00–04:00) vs daytime average flow.
  3. `pressure_bar`: Hydraulic zone pressure.
  4. `nrw_deviation_from_rolling`: Absolute difference from 7-day rolling baseline (current record strictly excluded from rolling window).
- **Evaluation Dataset:** 10,800 records across 60 zones over 180 days.
- **Validation Split:** Zone-held-out (42 zones for training, 18 zones held out).
- **Metrics:**
  - Label-informed ($\gamma = 0.0868$): Precision: 0.9238, Recall: 0.9238, F1: 0.9238
  - Fixed 5% ($\gamma = 0.0500$): Precision: 0.9922, Recall: 0.5695, F1: 0.7236
  - Naive Baseline ($\text{NRW} > 15\%$): Precision: 0.6677, Recall: 0.9910, F1: 0.7978

### 3.4 Hardware Emulator & Firmware
- **Firmware:** ESP32 C++ sketch in `hardware/firmware/smartnrw_gateway/smartnrw_gateway.ino`. Verified clean compile against the ESP32 toolchain. Implements interrupt-driven flow pulse counting, analog pressure ADC reads, NVS sequence counter, and offline ring buffer.
- **Emulator:** Python script in `tools/hardware_emulator/gateway_emulator.py`. Tested live against HTTP port 8000:
  - Successfully provisioned `GW-EMULATOR-01` via `provision_demo_gateway.py`.
  - Executed 8 cycles with simulated 2-cycle uplink drop, 6-reading local queue buffering, and post-outage batch flush.
  - Successfully rejected out-of-range flow (>50,000 L/min), triggering sensor faulted status.

### 3.5 Automated Test Suite Baseline
Pytest suite currently collects and executes **95 tests** in `apps/api/tests/`:
- `test_auth.py` (11 tests): Login success/failure, constant-time error timing, UUID subject, token validation, RBAC boundaries, Redis brute-force lockouts.
- `test_config.py` (4 tests): Production safety constraints (rejection of placeholder secrets and default DB URLs).
- `test_devices.py` (34 tests): Device lifecycle, API key hashing, unit normalizations (L/s, L/min, m³/h, bar, kPa, psi), timestamp drift, duplicate idempotency, sensor fault/recovery cycles.
- `test_full_chain_scenarios.py` (3 tests): Full end-to-end integration sequences from hardware reading to alert generation and resolution.
- `test_health.py` (4 tests): Public liveness/readiness vs authenticated `/health/full`.
- `test_maintenance.py` (7 tests): Work order creation, alert linking, state transitions, terminal state enforcement.
- `test_nrw.py` (7 tests): Trapezoidal integration mathematical accuracy, negative NRW flags, input validation.
- `test_simulator_ai_alerts.py` (12 tests): Normal vs leak simulation, AI anomaly triggering, CSV import, alert lifecycle.
- `test_validation.py` (9 tests): Physical bound checks, negative flow rejection, inactive sensor protection.
- `test_worker.py` (4 tests): Decoupled analysis worker execution, idempotency, admin authorization.

---

## 4. Current Limitations & Honest Technical Boundaries

1. **Authentication:**
   - JWT stored in `localStorage` on the frontend (vulnerable to XSS).
   - Only `admin` can register users via `POST /auth/register`; no public signup flow exists.
   - No email verification, password reset, or session invalidation tokens.
   - Roles currently limited to `ADMIN`, `ENGINEER`, `VIEWER` (no `OPERATOR` role).
2. **Hydraulic Simulation:**
   - Simulation is currently time-series statistical curve modeling in `apps/api/app/services/data_source_service.py`. It is **not** physics-based hydraulic simulation (no EPANET network, no pipe friction, no head loss equations).
3. **IoT Gateway Execution:**
   - Software hardware emulator accurately simulates the REST wire protocol and failure modes, but no physical board or physical transducer has been deployed in a real pipe network.
4. **Live Telemetry:**
   - Frontend relies on manual HTTP re-fetching or periodic polling; no WebSocket or Server-Sent Events (SSE) pipe exists.
5. **Visualization:**
   - Dashboard uses 2D Recharts line graphs; no interactive 3D piping, spatial GIS, or hydraulic network layout exists.

---

## 5. Transition Plan to SmartNRW v2

This baseline audit certifies that all 95 tests and core backend services are healthy and operational. SmartNRW v2 will preserve this foundation while building:
1. **Phase 2:** Multi-user authentication, self-signup (`/signup`), password reset, expanded `OPERATOR` role, and audit system.
2. **Phase 3 & 4:** EPANET hydraulic network modeling (`simulation/hydraulic/`) generating physical pressures and flows.
3. **Phase 5:** Simulation Controller connecting EPANET states to virtual sensors and API ingestion.
4. **Phase 6:** Wokwi IoT electronics simulation with ESP32 gateway circuit.
5. **Phase 7 & 8:** Live WebSocket event layer streaming telemetry directly to client consoles.
6. **Phase 9:** Redesigned water-utility operations console with IBM Plex typography.
7. **Phase 10:** Three.js 3D water network with real particle flow speed and interactive pipe/sensor inspection.
