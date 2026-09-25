# SmartNRW — Complete API Contract Specification

**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Document:** `docs/API-CONTRACT.md`  
**Purpose:** Authoritative reference for all 32 existing API endpoints plus the planned v2 extensions (Authentication, Simulation, WebSockets).  
**Status:** FROZEN BASELINE & TARGET SPECIFICATION  

---

## 1. Authentication & Security Conventions

1. **User Authentication:** Header `Authorization: Bearer <access_token>` containing a signed HMAC-SHA256 JWT with subject `sub=<user_uuid>` and claim `role=<user_role>`. Tokens expire in 30 minutes.
2. **Device Authentication:** Header `X-Device-Key: <raw_hex_key>` where `<raw_hex_key>` is a 64-character hex string (256-bit entropy). Checked against SHA-256 hash in `devices.api_key_hash`.
3. **Roles:**
   - Current Baseline: `admin`, `engineer`, `viewer`.
   - v2 Extension: Adding `operator` (between engineer and viewer).
4. **Standard Error Envelope:**
   ```json
   {
     "detail": "Descriptive human-readable error string"
   }
   ```
5. **Rate Limiting:**
   - `/auth/login`: Maximum 5 failed attempts per IP per 5-minute sliding window (Redis backed). Returns HTTP 429.
   - `/api/v1/readings/batch`: Device-level rate limits per minute.

---

## 2. Complete Inventory of Existing Endpoints (32 Routes)

### 2.1 Core Health & System
- `GET /` — Public root status. Returns `{"service": "SmartNRW API", "status": "running", "version": "0.1.0"}`.
- `GET /health` — Public liveness probe. Returns `{"status": "ok"}`.
- `GET /health/db` — Public database connectivity check. Returns `{"status": "ok", "database": "postgres"}`.
- `GET /health/full` — **Authenticated** aggregate readiness check (any logged-in role). Checks DB, Redis, Background Worker heartbeat, AI Model path, and API health. Returns HTTP 200 with component statuses.
- `GET /admin/ping` — Admin-only probe (`require_role(UserRole.ADMIN)`). Returns `{"message": "pong", "user": ...}`.

### 2.2 Authentication & User Lifecycle
- `POST /auth/login`
  - **Auth:** Public.
  - **Body:** `{"email": "user@example.com", "password": "SecurePassword123!"}`
  - **Response (200):** `{"access_token": "...", "token_type": "bearer", "user": {"id": "...", "email": "...", "full_name": "...", "role": "admin", "is_active": true, "created_at": "..."}}`
  - **Errors:** 401 (Generic "Invalid email or password"), 429 (Rate limited after 5 failures).
- `GET /auth/me`
  - **Auth:** Any logged-in user.
  - **Response (200):** `UserOut` schema.
- `POST /auth/register`
  - **Auth:** Admin only.
  - **Body:** `{"email": "eng@example.com", "password": "Password123!", "full_name": "Jane Doe", "role": "engineer"}`
  - **Response (201):** `UserOut` schema.
  - **Errors:** 400 (Email already registered), 403 (Non-admin caller).

### 2.3 Water Zones & Sensor Onboarding
- `GET /zones`
  - **Auth:** Any logged-in user.
  - **Response (200):** List of `[{"id": "...", "name": "Zone A", "code": "ZA-01", "description": "Central"}]`.
- `GET /zones/{zone_id}/sensors`
  - **Auth:** Any logged-in user.
  - **Response (200):** List of sensors belonging to the zone including active, simulated, and fault statuses.
- `POST /zones/{zone_id}/sensors`
  - **Auth:** Admin only.
  - **Body:** `{"sensor_type": "flow_inlet", "serial_number": "SN-FLOW-01", "is_simulated": false}`
  - **Response (201):** `SensorOut` schema.

### 2.4 Telemetry & Manual Readings
- `POST /readings/water`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"sensor_id": "...", "value": 84.6, "unit": "L/min", "recorded_at": "2026-09-24T10:00:00Z"}`
  - **Response (201):** `WaterReadingOut`.
  - **Validation:** $0 \le \text{value} \le 100,000$, non-future timestamp.
- `POST /readings/consumption`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"zone_id": "...", "consumer_reference": "CUST-001", "volume_liters": 150.0, "is_billed": true, "recorded_at": "..."}`
  - **Response (201):** `ConsumptionReadingOut`.

### 2.5 Hardware & IoT Gateway API (`/api/v1/`)
- `POST /api/v1/devices/register`
  - **Auth:** Admin only.
  - **Body:** `{"device_id": "GW-001", "name": "North Gate", "zone_id": "...", "manufacturer": "Espressif", "model": "ESP32", "firmware_version": "1.0.0", "protocol": "https"}`
  - **Response (201):** `DeviceRegisterOut` with `api_key` returned **exactly once**.
- `GET /api/v1/devices`
  - **Auth:** Any logged-in user.
  - **Response (200):** List of registered devices with `is_online` derived dynamically from `last_heartbeat_at`.
- `GET /api/v1/devices/{device_id}`
  - **Auth:** Any logged-in user.
  - **Response (200):** `DeviceOut`.
- `POST /api/v1/devices/{device_id}/revoke`
  - **Auth:** Admin only.
  - **Response (200):** Sets status to `REVOKED`. Device key can never authenticate again.
- `POST /api/v1/devices/{device_id}/test-connection`
  - **Auth:** Any logged-in user.
  - **Response (200):** Diagnostics checking device existence, credential activity, zone integrity, heartbeat recency, and DB write readiness.
- `POST /api/v1/devices/heartbeat`
  - **Auth:** Device Key (`X-Device-Key`).
  - **Body:** `{"firmware_version": "1.0.1"}`
  - **Response (200):** `{"device_id": "...", "status": "active", "last_heartbeat_at": "..."}`.
- `POST /api/v1/readings/batch`
  - **Auth:** Device Key (`X-Device-Key`).
  - **Body:**
    ```json
    {
      "readings": [
        {
          "sensor_id": "uuid-here",
          "client_reading_id": "seq-1001",
          "value": 1.41,
          "unit": "L/s",
          "timestamp": "2026-09-24T10:00:00Z"
        }
      ]
    }
    ```
  - **Response (201):** Partial-success batch result:
    ```json
    {
      "total": 1,
      "accepted": 1,
      "rejected": 0,
      "duplicates": 0,
      "results": [
        {"client_reading_id": "seq-1001", "accepted": true, "reading_id": "...", "reason": null}
      ]
    }
    ```
  - **Normalization Matrix:**
    - `L/s` $\rightarrow \times 60 \rightarrow$ `L/min`
    - `m3/h` $\rightarrow \times (1000/60) \rightarrow$ `L/min`
    - `kPa` $\rightarrow \div 100 \rightarrow$ `bar`
    - `psi` $\rightarrow \times 0.0689476 \rightarrow$ `bar`
  - **Fault Protection:** Values exceeding plausible limits ($>50,000\text{ L/min}$, $>25\text{ bar}$) trigger `is_faulted = true` on the sensor. Sensor requires 3 consecutive valid samples to clear fault.

### 2.6 Deterministic NRW Accounting
- `POST /nrw/calculate`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"zone_id": "...", "period_start": "2026-09-24T00:00:00Z", "period_end": "2026-09-24T23:59:59Z"}`
  - **Response (201):** Calculated `NRWRecord` with trapezoidal integrated `input_volume_liters`, `billed_consumption_liters`, `nrw_volume_liters`, `nrw_percentage`, and `data_quality_flag`.
- `GET /nrw/{zone_id}`
  - **Auth:** Any logged-in user.
  - **Response (200):** Historical list of computed NRW records.

### 2.7 AI Anomaly Detection
- `POST /ai/predict/{nrw_record_id}`
  - **Auth:** Engineer or Admin.
  - **Response (200):** `{"anomaly": true, "risk_score": 0.85, "severity": "high", "reasons": {...}, "model_version": "isoforest-v1-..."}`.
- `GET /ai/predictions/{zone_id}`
  - **Auth:** Any logged-in user.
  - **Response (200):** Historical predictions for zone.

### 2.8 Alerts & Maintenance Workflow
- `GET /alerts/{zone_id}`
  - **Auth:** Any logged-in user.
  - **Response (200):** Alerts list with severity (`low`, `medium`, `high`, `critical`) and status (`open`, `acknowledged`, `resolved`).
- `POST /alerts/{alert_id}/transition`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"status": "acknowledged"}`
- `POST /maintenance`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"zone_id": "...", "alert_id": "...", "description": "Pipe repair", "assigned_to": "Field Tech A"}`
  - **Response (201):** Links task to alert and moves alert to `acknowledged`.
- `GET /maintenance/{zone_id}`
  - **Auth:** Any logged-in user.
  - **Response (200):** Work orders list.
- `POST /maintenance/{task_id}/transition`
  - **Auth:** Engineer or Admin.
  - **Body:** `{"status": "completed"}`. Completing task moves linked alert to `resolved`.

### 2.9 Background Worker & Synthetic Data Sources
- `POST /worker/run-once` — Admin-only trigger of background analysis cycle.
- `POST /data-sources/simulate/{zone_id}` — Generates normal/leak diurnal curves.
- `POST /data-sources/demo/{zone_id}` — Chained simulation, NRW calc, and AI scoring.
- `POST /data-sources/import-csv` — Bulk upload of historical telemetry.

---

## 3. SmartNRW v2 Target Endpoints

### 3.1 Authentication & User Management (Phase 2)
- `POST /auth/signup` — Public user self-registration (`name`, `email`, `password`, `organization`). Default status: `PENDING`.
- `POST /auth/forgot-password` — Initiates password reset token generation.
- `POST /auth/reset-password` — Validates token and updates password.
- `GET /admin/users` — Admin list of all user accounts with status and roles.
- `PUT /admin/users/{user_id}/role` — Admin role assignment (`admin`, `engineer`, `operator`, `viewer`).
- `PUT /admin/users/{user_id}/status` — Admin account suspension/activation (`ACTIVE`, `SUSPENDED`).
- `GET /admin/audit` — Admin view of operational audit log trail.

### 3.2 EPANET Hydraulic Simulation Controller (Phase 5)
- `POST /simulation/start` — Starts simulation clock with specified scenario (`normal`, `leak`, `valve_closed`, `pressure_drop`).
- `POST /simulation/pause` — Pauses time progression.
- `POST /simulation/reset` — Restores initial hydraulic state.
- `POST /simulation/inject-fault` — Injects live burst, pump failure, or PRV shutoff at a specific pipe/node.
- `GET /simulation/state` — Retrieves current hydraulic node pressures, pipe flows, and tank levels.
- `GET /simulation/network-topology` — Returns nodes, pipes, coordinates, and connectivity for 3D rendering.

### 3.3 Live WebSocket Telemetry (Phase 8)
- `WS /ws/live`
  - Client connects with `?token=<jwt>`.
  - Server pushes real-time JSON packets on every simulation step or reading ingestion:
    ```json
    {
      "event": "TELEMETRY_UPDATE",
      "timestamp": "2026-09-24T10:00:00Z",
      "zone_id": "Zone A",
      "flows": [{"sensor_id": "...", "value": 84.6}],
      "pressures": [{"sensor_id": "...", "value": 2.14}],
      "nrw": {"volume": 450.0, "percentage": 18.2},
      "active_alert": null
    }
    ```
