# Hardware Emulator

A **software emulator** for a real IoT gateway (ESP32/PLC/Raspberry Pi/etc.),
speaking the exact same wire protocol real hardware would use against
SmartNRW's `/api/v1` hardware API. Built and actually run — end to end,
over real HTTP, against a genuinely running server — as part of closing
the gap between "the platform-side integration layer is implemented and
unit-tested" and "the full ingestion contract has been exercised the way
a real client would exercise it."

## What this proves, precisely

Every request these scripts make is real HTTP, sent to a real running
FastAPI process (`uvicorn app.main:app`), not `pytest`'s in-process ASGI
transport. Running them for real — not just reading the code — caught a
genuine bug in the emulator itself (see "Bugs this actually caught,"
below), which is exactly the kind of thing that only surfaces when you
run something for real rather than trust that it should work.

Confirmed, live, in this order:

1. **Commissioning workflow** (`provision_demo_gateway.py`) — admin login,
   sensor onboarding via `POST /zones/{zone_id}/sensors` (added in this
   round specifically because this workflow needed it and it didn't
   exist), device registration via `POST /api/v1/devices/register`
   (one-time API key reveal), and a connection test — all real HTTP
   calls, all successful, with the connection test correctly reporting
   `FAILED` on `heartbeat_recent` before any heartbeat had ever been
   sent (correct behavior, not a bug — a device that has never reported
   in should not test as healthy).
2. **Unit-variety normalization over the wire** — the emulator rotates
   reported units per cycle (`L/min`/`L/s`/`m3/h` for flow, `bar`/`kPa`/`psi`
   for pressure, `L`/`m3` for consumption) and the server's real
   normalization logic converted every one back to the correct canonical
   value, confirmed by cross-checking the emulator's intended physical
   quantity against what actually landed in the database.
3. **Real network-outage buffering and batch flush** — a simulated
   uplink drop caused the emulator to buffer 6 readings locally across
   two cycles, then flush all 6 in a single batch on "reconnect";
   the server accepted all 6 (`accepted=6, rejected=0, duplicates=0`).
4. **Real, live fault detection** — a deliberately-injected out-of-range
   flow reading (999999 m3/h) was rejected with the exact expected
   reason (`normalized value 16666650.00 L/min ... outside the plausible
   range`), and `GET /zones/{zone_id}/sensors` immediately reflected
   `is_faulted: true` with that exact reason — for the flow sensor only;
   the pressure and consumption sensors from the same device correctly
   stayed `is_faulted: false`.
5. **Real-time offline detection** — after the emulator run ended, simply
   letting real wall-clock time pass past `DEVICE_OFFLINE_THRESHOLD_SECONDS`
   (180s) and then calling `GET /api/v1/devices` again showed
   `is_online: false` — this was not manufactured by manipulating a clock
   in a test; it happened because real time actually passed between two
   tool calls in this build session.

## What this does NOT prove

This is still software pretending to be hardware. No real sensor, no
real ADC noise, no real electrical fault mode, no real manufacturer
firmware, no real unreliable radio link, no real dropped TCP connection
(the "outage" is a deliberate pause in the script, not a genuine network
failure). Anyone citing results from this tool should describe it as **"a
hardware emulator, verified over real HTTP against a live server"** —
never as "physical hardware, tested."

## A real finding this run surfaced: real-time emulation vs. the NRW/AI engine's assumptions

Running `POST /nrw/calculate` and `POST /ai/predict/{id}` against the
emulator's actual ingested data (not a hypothetical — this was run for
real) surfaced a genuine boundary, not a bug in the underlying engine:

- **NRW calculation** over the emulator's ~8 real seconds of data,
  integrated across a naively-chosen 60-second window, produced a
  negative NRW percentage. The engine correctly set
  `data_quality_flag: true` — this is the engine doing exactly what
  Section 9 of the README says it should: refusing to pretend a
  physically impossible result is normal. The root cause is entirely on
  the emulator side: real-time hardware emulation compressed into a few
  seconds does not produce enough data, spread over a wide enough window,
  to integrate a meaningful trapezoidal volume the way the simulator's
  historical-backfill generator does.
- **AI prediction** correctly refused outright:
  `"No flow readings in the 02:00-04:00 night window for zone ... —
  cannot compute night_flow_ratio without at least one night-window
  sample."` This is also correct behavior, not a bug — `night_flow_ratio`
  is one of the model's four features (Section 10 of the README), and a
  live demo run started at 11:51 UTC genuinely has no data from 02:00–04:00
  UTC. Getting a real AI prediction from this emulator would require
  either running it for real across an actual night window (hours, not
  seconds) or accepting this as a stated limitation of real-time
  emulation specifically.

**This is disclosed here deliberately, not smoothed over.** The
alternative — quietly picking parameters that produce a "clean-looking"
demo number — would be the exact kind of result-shaping this project has
refused to do with the AI evaluation numbers elsewhere (README Section
10). The correct, honest conclusion: this emulator conclusively proves
the ingestion contract (auth, normalization, idempotency, fault
detection, outage handling) works over real HTTP; it is not the right
tool for demonstrating the NRW/AI pipeline specifically — the existing
`POST /data-sources/demo/{zone_id}` endpoint (Section 4a/13 of the
README), which generates a proper historical backfill spanning real
night windows, remains the correct tool for that.

## A real bug this run caught

The emulator's first version needed the *inverse* of the server's
raw-unit-to-canonical conversion (to compute what value a given unit
should report so it normalizes back to an intended physical quantity),
but it reused the *same* forward formula instead of inverting it. This
silently generated physically absurd values whenever `m3/h` or `psi` was
randomly selected as the reported unit — caught only by actually running
the emulator against a live server and reading the real rejection reason
in the response, not by inspecting the conversion math in isolation.
Fixed in `gateway_emulator.py`'s `to_reported_unit()`.

## Usage

```bash
# 1. Start the real stack (Postgres, Redis, then the API — not through Docker
#    in this environment, but docker-compose up works identically in a real one)
cd apps/api
DATABASE_URL=... SECRET_KEY=... MODEL_PATH=... REDIS_URL=... \
  python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. Seed at least one zone (scripts/seed.py, or use an existing deployment)

# 3. Provision a demo gateway — real HTTP, real onboarding workflow
cd tools/hardware_emulator
python3 provision_demo_gateway.py \
  --api-url http://127.0.0.1:8000 \
  --admin-email admin@smartnrw.internal.example \
  --admin-password ChangeMe123! \
  --zone-id <a real zone UUID from GET /zones> \
  --device-id GW-EMULATOR-01

# 4. Run the emulator
python3 gateway_emulator.py \
  --config gateway_config.json \
  --scenario leak \
  --cycles 8 --interval 1 \
  --simulate-outage-at-cycle 3 --outage-duration-cycles 2 \
  --inject-fault-at-cycle 6
```

`gateway_config.json` contains a live device API key — treat it like any
other credential; it is `.gitignore`d and should never be committed.
It is **generated by `provision_demo_gateway.py`, not shipped** — this
repo ships only `gateway_config.example.json` as a template. (Note,
2026-09-05: an earlier packaging round did accidentally ship a real
generated `gateway_config.json` in `smart-nrw-v8_2.zip`, containing a
device API key valid only against that session's own throwaway sandbox
database — not a real deployment. Caught during review, removed, and
the zip's packaging process fixed to not include this file going
forward.)
