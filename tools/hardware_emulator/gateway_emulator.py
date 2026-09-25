#!/usr/bin/env python3
"""
gateway_emulator.py — a software stand-in for a real IoT gateway
(ESP32/PLC/Pi), speaking the exact same wire protocol real hardware
would use against SmartNRW's /api/v1 hardware API.

WHAT THIS PROVES, PRECISELY: every request below is real HTTP, sent to a
genuinely running FastAPI server (not pytest's in-process ASGI transport),
using the real device-key header, the real JSON contract, and the real
per-device idempotency key. Unit variety, network-outage buffering and
retry, and out-of-range fault injection are all exercised for real, over
the wire, not asserted in a unit test. This is meaningfully closer to
what a real gateway integration looks like than any prior verification in
this project (Section 0/0a of the README/report).

WHAT THIS DOES NOT PROVE: this is still software pretending to be
hardware. There is no real sensor, no real ADC noise, no real electrical
fault mode, no real manufacturer firmware, no real unreliable radio link
— the "network outage" below is a deliberate, controlled pause in this
script, not a genuine dropped connection. Anyone reading results from
this tool should describe it as "a hardware emulator, tested over real
HTTP" — never as "physical hardware, tested."

Run provision_demo_gateway.py first to produce the config file this reads.
"""
import argparse
import json
import random
import time
import uuid
from datetime import datetime, timezone
from urllib import error, request


def call(base_url: str, method: str, path: str, headers: dict, body: dict | None = None, timeout: int = 10) -> tuple[int, dict]:
    url = f"{base_url}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {"detail": "(non-JSON error body)"}
    except error.URLError as e:
        return 0, {"detail": f"connection failed: {e}"}


FLOW_UNITS = ["L/min", "L/s", "m3/h"]  # rotated across cycles to prove real server-side normalization runs over the wire, not just in unit tests
PRESSURE_UNITS = ["bar", "kPa", "psi"]
VOLUME_UNITS = ["L", "m3"]

# Mirrors services/hardware_service.py's own raw-unit -> canonical
# conversion factors EXACTLY (raw_value * factor = canonical_value) — the
# single source of truth this emulator's inverse must match, or a
# randomly-chosen non-canonical unit would round-trip to the wrong
# physical quantity.
_TO_CANONICAL_FACTOR = {
    "L/min": 1.0, "L/s": 60.0, "m3/h": 1000.0 / 60.0,
    "bar": 1.0, "kPa": 0.01, "psi": 0.0689476,
    "L": 1.0, "m3": 1000.0,
}


def to_reported_unit(canonical_value: float, unit: str) -> float:
    """Inverse of the server's raw-unit -> canonical conversion: given a
    physical quantity already expressed in the canonical unit, computes
    what value THIS unit would need to report so the server's own
    normalize_reading() converts it back to the same canonical quantity.
    raw = canonical / factor, since the server computes
    canonical = raw * factor.

    Found and fixed as a real bug during the emulator's first live run:
    an earlier version of this function applied the SAME factor as a
    multiplier instead of a divisor — i.e. reused the forward conversion
    instead of inverting it — which silently generated physically absurd
    values (a "leak-scenario" flow of ~1700 L/min reported as "m3/h"
    became a raw value large enough that the server's OWN correct
    conversion turned it into hundreds of thousands of L/min, well past
    the plausibility bound, and got rejected as a fault). Caught by
    actually running the emulator against a live server and reading the
    real rejection reasons in the response — not by inspecting the
    conversion math in isolation, which is exactly the kind of bug a
    live, real-HTTP run is for catching.
    """
    return canonical_value / _TO_CANONICAL_FACTOR[unit]


class GatewayState:
    """Local buffer standing in for what a real gateway's flash/SD-card
    buffer would hold while its uplink is down — see --simulate-outage."""
    def __init__(self):
        self.pending: list[dict] = []


def log(msg: str):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def generate_cycle_readings(cfg: dict, scenario: str, progress: float, rng: random.Random, inject_fault: bool) -> list[dict]:
    """progress: 0.0 -> 1.0 across the whole emulator run, used to ramp a
    leak scenario's severity — same design intent as
    services/data_source_service.py's simulator (severity climbs over
    time, night-flow-style elevation), compressed into wall-clock minutes
    instead of simulated days since this runs live for a demo, not
    generating a historical backfill. That compression is a real,
    disclosed limitation: an actual leak's night-flow signature plays out
    over 24-hour cycles, which this real-time emulator cannot wait for."""
    base_flow = 1000.0
    base_pressure = 4.2
    base_consumption_rate = 800.0  # L per cycle, billed

    if scenario == "leak":
        severity = min(progress * 1.5, 1.0)
        flow = base_flow * (1.0 + severity * rng.uniform(0.8, 1.6)) + rng.uniform(-15, 15)
        pressure = max(base_pressure - severity * rng.uniform(0.4, 1.0), 0.4)
        consumption = base_consumption_rate  # billed consumption doesn't rise with a leak — that's the whole point of NRW
    else:
        flow = base_flow + rng.uniform(-25, 25)
        pressure = base_pressure + rng.uniform(-0.1, 0.1)
        consumption = base_consumption_rate + rng.uniform(-20, 20)

    flow_unit = rng.choice(FLOW_UNITS)
    pressure_unit = rng.choice(PRESSURE_UNITS)
    volume_unit = rng.choice(VOLUME_UNITS)

    readings = [
        {
            "sensor_id": cfg["sensor_ids"]["flow_inlet"],
            "client_reading_id": str(uuid.uuid4()),
            "value": round(to_reported_unit(flow, flow_unit), 3),
            "unit": flow_unit,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        {
            "sensor_id": cfg["sensor_ids"]["pressure"],
            "client_reading_id": str(uuid.uuid4()),
            "value": round(to_reported_unit(pressure, pressure_unit), 4),
            "unit": pressure_unit,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        {
            "sensor_id": cfg["sensor_ids"]["consumer_meter"],
            "client_reading_id": str(uuid.uuid4()),
            "value": round(to_reported_unit(consumption, volume_unit), 3),
            "unit": volume_unit,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    ]

    if inject_fault:
        # A genuinely impossible flow value — proves fault-flagging fires
        # over the real wire, not just inside a unit test. Overwrites the
        # flow reading generated above for this cycle.
        readings[0] = {
            "sensor_id": cfg["sensor_ids"]["flow_inlet"],
            "client_reading_id": str(uuid.uuid4()),
            "value": 999999.0,
            "unit": "m3/h",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return readings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="gateway_config.json")
    ap.add_argument("--scenario", choices=["normal", "leak"], default="normal")
    ap.add_argument("--cycles", type=int, default=10, help="Number of ingestion cycles to run")
    ap.add_argument("--interval", type=float, default=2.0, help="Seconds between cycles (real wall-clock time)")
    ap.add_argument("--simulate-outage-at-cycle", type=int, default=None,
                     help="Cycle number at which to simulate a dropped uplink: readings are buffered locally instead of sent")
    ap.add_argument("--outage-duration-cycles", type=int, default=2)
    ap.add_argument("--inject-fault-at-cycle", type=int, default=None,
                     help="Cycle number at which to send one deliberately out-of-range flow reading")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = json.load(f)

    rng = random.Random(args.seed)
    headers = {"X-Device-Key": cfg["api_key"]}
    state = GatewayState()

    log(f"Gateway emulator starting — device_id={cfg['device_id']}, zone_id={cfg['zone_id']}, scenario={args.scenario}")
    log("This is a SOFTWARE EMULATOR speaking real HTTP to a real server — not physical hardware.")

    in_outage = False
    outage_ends_at = None

    for cycle in range(1, args.cycles + 1):
        progress = cycle / args.cycles

        if args.simulate_outage_at_cycle == cycle:
            in_outage = True
            outage_ends_at = cycle + args.outage_duration_cycles
            log(f"cycle {cycle}: SIMULATING UPLINK OUTAGE — readings will buffer locally, not sent")

        inject_fault = (args.inject_fault_at_cycle == cycle)
        readings = generate_cycle_readings(cfg, args.scenario, progress, rng, inject_fault)

        if in_outage:
            state.pending.extend(readings)
            log(f"cycle {cycle}: buffered {len(readings)} readings locally (outage in progress, {len(state.pending)} total buffered)")
            if cycle + 1 >= outage_ends_at:
                in_outage = False
                log(f"cycle {cycle}: UPLINK RESTORED — flushing {len(state.pending)} buffered readings in one batch")
                readings = state.pending
                state.pending = []
            else:
                time.sleep(args.interval)
                continue

        status, body = call(cfg["api_url"], "POST", "/api/v1/readings/batch", headers, {"readings": readings})
        if status == 201:
            log(f"cycle {cycle}: POST /readings/batch -> 201 "
                f"(accepted={body['accepted']} rejected={body['rejected']} duplicates={body['duplicates']})")
            for r in body["results"]:
                if not r["accepted"]:
                    log(f"           REJECTED {r['client_reading_id']}: {r['reason']}")
        else:
            log(f"cycle {cycle}: POST /readings/batch -> {status} {body}")

        hb_status, hb_body = call(cfg["api_url"], "POST", "/api/v1/devices/heartbeat", headers, {"firmware_version": "emu-1.0"})
        log(f"cycle {cycle}: heartbeat -> {hb_status}")

        time.sleep(args.interval)

    log("Run complete.")
    log(f"Verify results with: curl {cfg['api_url']}/api/v1/devices -H 'Authorization: Bearer <admin token>'")
    log(f"Or check sensor fault state: curl {cfg['api_url']}/zones/{cfg['zone_id']}/sensors -H 'Authorization: Bearer <admin token>'")


if __name__ == "__main__":
    main()
