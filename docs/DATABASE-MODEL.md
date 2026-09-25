# SmartNRW — Complete Database Schema & Entity Model

**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Document:** `docs/DATABASE-MODEL.md`  
**Purpose:** Comprehensive relational database model specification, covering all 11 existing PostgreSQL tables, integrity constraints, and planned v2 schema extensions.  
**Status:** FROZEN BASELINE & TARGET SCHEMA  

---

## 1. Entity-Relationship Diagram (Baseline Schema)

```mermaid
erDiagram
    water_zones ||--o{ sensors : contains
    water_zones ||--o{ devices : contains
    water_zones ||--o{ nrw_records : calculates
    water_zones ||--o{ ai_predictions : evaluates
    water_zones ||--o{ alerts : raises
    water_zones ||--o{ maintenance_records : tracks
    water_zones ||--o{ consumption_readings : records

    sensors ||--o{ water_readings : produces
    devices ||--o{ water_readings : transmits
    devices ||--o{ consumption_readings : transmits

    nrw_records ||--o| ai_predictions : scores
    ai_predictions ||--o| alerts : triggers
    alerts ||--o| maintenance_records : assigns

    users ||--o{ audit_logs : logs
```

---

## 2. Table-by-Table Technical Specification (Existing 11 Tables)

### 2.1 `water_zones`
Defines district metering areas (DMAs) or pressure zones.
- `id` (UUID, Primary Key, default `uuid4()`)
- `name` (VARCHAR(255), NOT NULL) — e.g. "Zone A - Central District"
- `code` (VARCHAR(50), NOT NULL, UNIQUE) — e.g. "ZA-01"
- `description` (TEXT, NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL, default `utc_now`)

### 2.2 `sensors`
Physical or virtual measurement points bound to a hydraulic zone.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id` ON DELETE CASCADE)
- `sensor_type` (VARCHAR(14), NOT NULL) — Enum: `flow_inlet`, `flow_outlet`, `pressure`, `consumer_meter`
- `serial_number` (VARCHAR(100), NOT NULL, UNIQUE) — e.g. "SN-FLOW-001"
- `is_active` (BOOLEAN, NOT NULL, default `True`)
- `is_simulated` (BOOLEAN, NOT NULL, default `False`)
- `is_faulted` (BOOLEAN, NOT NULL, default `False`) — Set automatically on physical bounds violation
- `last_fault_reason` (TEXT, NULL)
- `last_fault_at` (TIMESTAMPTZ, NULL)
- `consecutive_clean_readings` (INTEGER, NOT NULL, default 0) — Tracks recovery counter (3 clean reads clear fault)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.3 `devices`
IoT microcontrollers / gateways (ESP32) authorized to ingest readings.
- `id` (UUID, Primary Key)
- `device_id` (VARCHAR(100), NOT NULL, UNIQUE) — Human identifier, e.g. "GW-001"
- `name` (VARCHAR(255), NOT NULL)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `manufacturer` (VARCHAR(100), NULL)
- `model` (VARCHAR(100), NULL)
- `firmware_version` (VARCHAR(50), NULL)
- `protocol` (VARCHAR(10), NOT NULL) — Enum: `https`, `mqtt`, `industrial`
- `status` (VARCHAR(7), NOT NULL) — Enum: `active`, `revoked`
- `api_key_hash` (VARCHAR(64), NOT NULL) — SHA-256 hash of the 256-bit API key
- `last_heartbeat_at` (TIMESTAMPTZ, NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL)
- *Note:* `is_online` is computed dynamically: `(now - last_heartbeat_at) < 180s`.

### 2.4 `water_readings`
Time-series measurements for flow and pressure.
- `id` (UUID, Primary Key)
- `sensor_id` (UUID, NOT NULL, FK $\rightarrow$ `sensors.id` ON DELETE CASCADE)
- `device_id` (UUID, NULL, FK $\rightarrow$ `devices.id` ON DELETE SET NULL)
- `client_reading_id` (VARCHAR(100), NULL) — Gateway idempotency key
- `value` (DOUBLE PRECISION, NOT NULL) — Normalized canonical value (`L/min` or `bar`)
- `unit` (VARCHAR(20), NOT NULL) — Canonical unit (`L/min` or `bar`)
- `raw_value` (DOUBLE PRECISION, NULL) — Original reported value from device
- `raw_unit` (VARCHAR(20), NULL) — Original reported unit (`L/s`, `m3/h`, `kPa`, `psi`)
- `source` (VARCHAR(10), NOT NULL) — Enum: `simulated`, `csv_import`, `device`, `manual`
- `data_quality_flag` (BOOLEAN, NOT NULL, default `False`)
- `recorded_at` (TIMESTAMPTZ, NOT NULL) — Indexed
- `created_at` (TIMESTAMPTZ, NOT NULL)
- *Constraints:* UNIQUE(`device_id`, `client_reading_id`) WHERE `client_reading_id IS NOT NULL`.

### 2.5 `consumption_readings`
Customer water meter consumption readings.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `consumer_reference` (VARCHAR(100), NULL)
- `volume_liters` (DOUBLE PRECISION, NOT NULL) — Volume consumed in liters
- `is_billed` (BOOLEAN, NOT NULL, default `True`)
- `sensor_id` (UUID, NULL, FK $\rightarrow$ `sensors.id`)
- `device_id` (UUID, NULL, FK $\rightarrow$ `devices.id`)
- `client_reading_id` (VARCHAR(100), NULL)
- `raw_value` (DOUBLE PRECISION, NULL)
- `raw_unit` (VARCHAR(20), NULL)
- `source` (VARCHAR(10), NOT NULL)
- `recorded_at` (TIMESTAMPTZ, NOT NULL) — Indexed
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.6 `nrw_records`
Water balance calculations over discrete accounting windows.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `period_start` (TIMESTAMPTZ, NOT NULL)
- `period_end` (TIMESTAMPTZ, NOT NULL)
- `input_volume_liters` (DOUBLE PRECISION, NOT NULL) — Calculated via trapezoidal flow integration
- `billed_consumption_liters` (DOUBLE PRECISION, NOT NULL)
- `nrw_volume_liters` (DOUBLE PRECISION, NOT NULL) — `input_volume - billed_consumption`
- `nrw_percentage` (DOUBLE PRECISION, NOT NULL) — `(nrw_volume / input_volume) * 100`
- `data_quality_flag` (BOOLEAN, NOT NULL) — `True` if negative NRW or sparse samples
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.7 `ai_predictions`
Isolation Forest anomaly evaluation records.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `nrw_record_id` (UUID, NULL, FK $\rightarrow$ `nrw_records.id`)
- `anomaly` (BOOLEAN, NOT NULL)
- `risk_score` (DOUBLE PRECISION, NOT NULL) — Standardized anomaly score (0.0 to 1.0)
- `severity` (VARCHAR(8), NOT NULL) — Enum: `low`, `medium`, `high`, `critical`
- `reasons` (JSONB / JSON, NULL) — Contains feature contributions and `contamination_mode`
- `model_version` (VARCHAR(50), NOT NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.8 `alerts`
Operational warnings generated from AI anomaly predictions or sensor faults.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `prediction_id` (UUID, NULL, FK $\rightarrow$ `ai_predictions.id`)
- `severity` (VARCHAR(8), NOT NULL) — `low`, `medium`, `high`, `critical`
- `message` (TEXT, NOT NULL)
- `status` (VARCHAR(12), NOT NULL) — Enum: `open`, `acknowledged`, `resolved`
- `created_at` (TIMESTAMPTZ, NOT NULL)
- `resolved_at` (TIMESTAMPTZ, NULL)

### 2.9 `maintenance_records`
Work orders dispatched to field technicians to inspect and resolve leaks.
- `id` (UUID, Primary Key)
- `zone_id` (UUID, NOT NULL, FK $\rightarrow$ `water_zones.id`)
- `alert_id` (UUID, NULL, FK $\rightarrow$ `alerts.id`)
- `description` (TEXT, NOT NULL)
- `status` (VARCHAR(11), NOT NULL) — Enum: `pending`, `in_progress`, `completed`, `cancelled`
- `assigned_to` (VARCHAR(255), NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL)
- `completed_at` (TIMESTAMPTZ, NULL)

### 2.10 `users`
Authenticated user credentials and system authorization roles.
- `id` (UUID, Primary Key)
- `email` (VARCHAR(255), NOT NULL, UNIQUE)
- `hashed_password` (VARCHAR(255), NOT NULL) — Argon2id hash
- `full_name` (VARCHAR(255), NOT NULL)
- `role` (VARCHAR(8), NOT NULL) — Enum: `admin`, `engineer`, `viewer` (Extending to `operator` in v2)
- `is_active` (BOOLEAN, NOT NULL, default `True`)
- `created_at` (TIMESTAMPTZ, NOT NULL)

### 2.11 `audit_logs`
Immutable compliance trail for administrative and security actions.
- `id` (UUID, Primary Key)
- `user_id` (UUID, NULL, FK $\rightarrow$ `users.id` ON DELETE SET NULL)
- `action` (VARCHAR(100), NOT NULL) — e.g. "USER_LOGIN_SUCCESS", "DEVICE_REGISTERED"
- `entity_type` (VARCHAR(100), NULL)
- `entity_id` (VARCHAR(100), NULL)
- `details` (TEXT, NULL)
- `ip_address` (VARCHAR(45), NULL)
- `created_at` (TIMESTAMPTZ, NOT NULL)

---

## 3. SmartNRW v2 Schema Extensions (Planned)

### 3.1 User Management Extensions (`users` table)
- `organization` (VARCHAR(255), NULL)
- `account_status` (VARCHAR(20), NOT NULL, default `'ACTIVE'`) — Enum: `PENDING`, `ACTIVE`, `SUSPENDED`
- `reset_token` (VARCHAR(100), NULL)
- `reset_token_expires_at` (TIMESTAMPTZ, NULL)
- `role` Enum extension: Add `'operator'`

### 3.2 EPANET Hydraulic Topology Tables (v2 Simulation)
```sql
CREATE TABLE hydraulic_nodes (
    id UUID PRIMARY KEY,
    zone_id UUID REFERENCES water_zones(id),
    epanet_id VARCHAR(50) NOT NULL UNIQUE,
    node_type VARCHAR(20) NOT NULL, -- 'junction', 'reservoir', 'tank'
    x_coord FLOAT NOT NULL,
    y_coord FLOAT NOT NULL,
    elevation FLOAT NOT NULL,
    base_demand FLOAT DEFAULT 0.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE hydraulic_pipes (
    id UUID PRIMARY KEY,
    zone_id UUID REFERENCES water_zones(id),
    epanet_id VARCHAR(50) NOT NULL UNIQUE,
    start_node_id UUID REFERENCES hydraulic_nodes(id),
    end_node_id UUID REFERENCES hydraulic_nodes(id),
    length_meters FLOAT NOT NULL,
    diameter_mm FLOAT NOT NULL,
    roughness FLOAT NOT NULL,
    status VARCHAR(10) DEFAULT 'open', -- 'open', 'closed', 'burst'
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### 3.3 Simulation Run Audit Table
```sql
CREATE TABLE simulation_runs (
    id UUID PRIMARY KEY,
    scenario_name VARCHAR(100) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    stopped_at TIMESTAMPTZ,
    time_step_seconds INTEGER DEFAULT 3600,
    status VARCHAR(20) NOT NULL, -- 'running', 'paused', 'completed'
    parameters JSONB
);
```
