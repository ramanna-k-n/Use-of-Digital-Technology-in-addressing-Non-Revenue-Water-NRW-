# SmartNRW — Hardware-in-the-Loop & Wokwi Simulation Guide

This document defines the **Simulated Hardware Testbed** for SmartNRW. The repository contains the firmware source and Wokwi configuration; Wokwi execution is an explicit verification step, not an assumed result of those files existing.

---

## 1. Academic Hardware Validation Tiers

SmartNRW explicitly formalizes three tiers of telemetry generation to ensure academic integrity:

| Tier | Name | Platform | Description |
|---|---|---|---|
| **Tier 1** | **Software Emulator** | Python Background Service | Deterministic mathematical simulation generating diurnal curves, synthetic meter drift, and burst leaks directly into the API or DB. Ideal for rapid CI/CD and stress testing. |
| **Tier 2** | **Simulated Hardware (HIL)** | Wokwi ESP32 Simulator | The C++ firmware source is prepared for Wokwi with GPIO interrupts, ADC sampling, NVS sequence persistence, and virtual Wi-Fi. A successful run must be recorded separately. |
| **Tier 3** | **Physical Bench Hardware** | ESP32 DevKit + Physical Sensors | Real physical ESP32 board, YF-S201 Hall-effect flow turbine, and 0.5V–4.5V piezoresistive pressure transducer on a bench plumbing rig. |

---

## 2. Wokwi Testbed Architecture

```text
  ┌─────────────────────────────────────────────────────────────┐
  │                 Wokwi Virtual Hardware                     │
  │                                                             │
  │   [Potentiometer] ──(Analog SIG)──> GPIO 34 (ADC1_CH6)       │
  │   (Pressure 0-10 bar)                                       │
  │                                                             │
  │   [Pushbutton / Pulse] ──(Pulse)──> GPIO 27 (IRAM ISR)      │
  │   (Flow Inlet YF-S201)                                      │
  │                                                             │
  │   [Pushbutton / Pulse] ──(Pulse)──> GPIO 26 (IRAM ISR)      │
  │   (Consumer Meter)                                          │
  │                                                             │
  │   [LED Green] <──(GPIO 2)── WiFi Connected Indicator        │
  │   [LED Blue]  <──(GPIO 4)── Telemetry Transmission Pulse     │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                    Virtual WiFi: "Wokwi-GUEST"
                                 │
                                 ▼
                     host.wokwi.internal:8000
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │              SmartNRW FastAPI Backend (Port 8000)          │
  │                                                             │
  │   POST /api/v1/readings/batch                               │
  │   Header: X-Device-Key: <PROVISIONED_DEVICE_KEY>            │
  │                                                             │
  │   [Idempotency Check] ──> [Sensor Validation] ──> [DB / AI] │
  └─────────────────────────────────────────────────────────────┘
```

---

## 3. Step-by-Step Simulation Setup

### Step 1: Device Registration via SmartNRW API
Physical and simulated devices cannot self-register; an administrative act is required:

1. Obtain an admin JWT token:
   ```bash
   curl -X POST "http://localhost:8000/auth/login" \
     -H "Content-Type: application/json" \
     -d '{"email":"admin@smartnrw.internal","password":"YourAdminPassword123!"}'
   ```
2. Register the Wokwi gateway:
   ```bash
   curl -X POST "http://localhost:8000/api/v1/devices/register" \
     -H "Authorization: Bearer <ADMIN_JWT>" \
     -H "Content-Type: application/json" \
     -d '{
       "device_id": "GW-WOKWI-01",
       "name": "Wokwi Simulated ESP32 Gateway",
       "zone_id": "<TARGET_ZONE_UUID>"
     }'
   ```
3. **Copy the returned `api_key` immediately** (it is never shown again).

### Step 2: Provision Virtual Sensors
Register the sensors corresponding to the Wokwi simulated inputs:
```bash
# 1. Flow Inlet Sensor
curl -X POST "http://localhost:8000/zones/<TARGET_ZONE_UUID>/sensors" \
  -H "Authorization: Bearer <ADMIN_JWT>" \
  -H "Content-Type: application/json" \
  -d '{"sensor_type": "flow_inlet", "serial_number": "WOKWI-FLOW-01", "is_simulated": true}'

# 2. Pressure Sensor
curl -X POST "http://localhost:8000/zones/<TARGET_ZONE_UUID>/sensors" \
  -H "Authorization: Bearer <ADMIN_JWT>" \
  -H "Content-Type: application/json" \
  -d '{"sensor_type": "pressure", "serial_number": "WOKWI-PRESS-01", "is_simulated": true}'
```

### Step 3: Configure Gateway Firmware
In `hardware/firmware/smartnrw_gateway/smartnrw_gateway.ino`, update the configuration block:
```cpp
// Wokwi Virtual WiFi
const char* WIFI_SSID     = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// SmartNRW Local API endpoint accessible from Wokwi
const char* SERVER_HOST   = "host.wokwi.internal";
const uint16_t SERVER_PORT = 8000;
const bool USE_TLS        = false; // Plain HTTP for local simulated bench

// Device Credentials
const char* DEVICE_API_KEY     = "<COPIED_DEVICE_KEY>";
const char* FLOW_SENSOR_ID     = "<FLOW_SENSOR_UUID>";
const char* PRESSURE_SENSOR_ID = "<PRESSURE_SENSOR_UUID>";
```

### Step 4: Run in Wokwi
1. Open [Wokwi](https://wokwi.com/projects/new/esp32) or the Wokwi VS Code Extension.
2. Load `hardware/diagram.json` and `hardware/firmware/smartnrw_gateway/smartnrw_gateway.ino`.
3. Click **Play / Start Simulation**.
4. Adjust the potentiometer to simulate water pressure variations (e.g. 2.5 to 4.0 bar).
5. Press the Flow button repeatedly to simulate turbine pulses.
6. Observe the Serial Monitor:
   ```text
   [WIFI] Connected to Wokwi-GUEST, IP: 10.0.1.25
   [NTP] Time synchronized: 2026-09-24T14:10:00Z
   [INGEST] Enqueued 2 readings (Seq: 104, 105)
  [POST] /api/v1/readings/batch -> 201 Created (2 accepted, 0 duplicate)
   ```
7. Verify the API response, database row, and zone-scoped live event. Do not describe Wokwi as verified until these steps have actually been executed and logs retained.
