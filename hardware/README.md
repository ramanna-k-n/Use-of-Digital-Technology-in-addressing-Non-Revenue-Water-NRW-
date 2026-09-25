# Hardware Folder — Honest Status

This folder (`hardware/`) contains a **design for physical hardware that
has not been built**. Read this file before treating anything else here
as more finished than it is.

## What's actually in this folder, and what "done" means for each

| File | What it is | Verified how | NOT verified |
|---|---|---|---|
| `BOM_AND_WIRING.md` | Parts list + wiring design, with calculated (not copied) resistor values for the pressure-sensor voltage divider | Component specs checked against publicly available datasheet figures; divider math independently recomputed | No physical continuity check, no multimeter measurement, no assembled circuit |
| `firmware/smartnrw_gateway/smartnrw_gateway.ino` | ESP32 firmware implementing the SmartNRW hardware API contract (device auth, batch ingestion, heartbeat, offline buffering, HTTPS, reboot-safe idempotency, flow + pressure + optional consumption) | Written directly against the actual backend source (`apps/api/app/schemas/device.py`, `api/routes_hardware.py`, `services/hardware_service.py`) at the time of writing, and cross-checked line-by-line against that source for API contract correctness (field names, header name, unit strings, endpoint paths). **Update, 2026-09-05: a later session did get a real ESP32 toolchain working** (`arduino-cli` + the ESP32 core + `ArduinoJson`, installed from GitHub release assets) and ran `arduino-cli compile --fqbn esp32:esp32:esp32` for real — it compiles clean, producing real `.bin`/`.elf` output (906,701 bytes flash, 50,056 bytes RAM). See `docs/DEVELOPMENT_HISTORY.md`'s 2026-09-05 entry for the full account, including a real ctags-related build issue that was diagnosed and fixed (not glossed over). | **Not flashed** to any board. **Not run** against any real sensor, real Wi-Fi network, or real HTTP server from actual hardware. No physical test of any kind. Compilation proves the C++ is syntactically and semantically valid against the real toolchain and libraries — it does **not** prove real-world electrical, sensor, or Wi-Fi behavior. |

## Why "written against the real API contract" is not the same as "tested"

The firmware code correctly matching the backend's Pydantic schemas and
route definitions (verified by direct comparison against that source, not
guessed from memory of a typical REST API) means the JSON this firmware
*would* send, if compiled and run, should be accepted by the real server —
the same way the software hardware emulator (`tools/hardware_emulator/`)
proves the *protocol* is correct. As of 2026-09-05 it additionally means:

- The code **does** compile under the real Arduino ESP32 core — verified
  directly, not assumed (see the table above and `docs/DEVELOPMENT_HISTORY.md`).

It still does **not** mean:
- The ADC/voltage-divider math produces accurate readings from a real
  sensor (component tolerance, ESP32 ADC non-linearity, and wiring
  mistakes are all real risks a multimeter check would catch — see
  `BOM_AND_WIRING.md` Section 2.3's calibration note).
- The Wi-Fi/HTTP/TLS stack behaves as written on real hardware under
  real network conditions.

## What would actually close this gap, in order of cost/effort

1. **Wokwi** (wokwi.com) — a browser-based ESP32 simulator that can run
   this `.ino` file's logic (Wi-Fi, HTTP, GPIO) without buying anything.
   This project's build environment cannot drive a browser-based
   external service, so this step has not been performed here — it is
   the recommended next step for whoever has interactive access to a
   browser, not something claimed as done.
2. **Physical build** — assemble `BOM_AND_WIRING.md`'s bill of materials,
   verify wiring with a multimeter per that document's explicit
   instructions, flash the firmware (already compiled — see above), and run it against a
   real (even LAN-local) instance of this backend.

Neither step has been performed. This file exists so that distinction is
impossible to miss.
