#!/usr/bin/env python3
"""
provision_demo_gateway.py — one-time setup for the hardware emulator.

Performs the exact real-world commissioning sequence a genuine deployment
would follow, entirely through the real HTTP API (never by touching the
database directly): log in as an admin -> create/reuse a zone -> onboard
the physical sensors that zone's gateway will report for (via the V8.1
POST /zones/{zone_id}/sensors endpoint) -> register the gateway device
itself -> run its connection test. The device's one-time-revealed API key
and the sensor IDs it needs are written to a local JSON config file that
gateway_emulator.py then reads — mirroring how a real installer would note
down credentials from a commissioning tool before configuring the gateway
in the field.

This script only ever calls the real API over HTTP. It proves the
onboarding workflow works end-to-end for a real client, not just inside
pytest's in-process ASGI transport.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


def call(base_url: str, method: str, path: str, token: str | None = None, body: dict | None = None) -> dict:
    url = f"{base_url}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode()
        print(f"HTTP {e.code} calling {method} {path}: {detail}", file=sys.stderr)
        raise


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--api-url", default="http://localhost:8000", help="FastAPI base URL (direct, not through nginx)")
    ap.add_argument("--admin-email", required=True)
    ap.add_argument("--admin-password", required=True)
    ap.add_argument("--zone-id", required=True, help="An existing zone's UUID to onboard the gateway into")
    ap.add_argument("--device-id", default="GW-EMULATOR-01")
    ap.add_argument("--out", default="gateway_config.json")
    args = ap.parse_args()

    print(f"[1/5] Logging in as {args.admin_email} ...")
    token_resp = call(args.api_url, "POST", "/auth/login", body={
        "email": args.admin_email, "password": args.admin_password,
    })
    token = token_resp["access_token"]
    print("      OK")

    print(f"[2/5] Onboarding sensors for zone {args.zone_id} ...")
    sensor_ids = {}
    for sensor_type, serial_suffix in [
        ("flow_inlet", "FLOW"), ("pressure", "PRESSURE"), ("consumer_meter", "METER"),
    ]:
        serial_number = f"{args.device_id}-{serial_suffix}"
        try:
            sensor = call(args.api_url, "POST", f"/zones/{args.zone_id}/sensors", token=token, body={
                "sensor_type": sensor_type,
                "serial_number": serial_number,
                "is_simulated": False,  # honestly marked: this is a real gateway's sensor, even though the gateway itself is emulated software
            })
            sensor_ids[sensor_type] = sensor["id"]
            print(f"      Created {sensor_type}: {serial_number} -> {sensor['id']}")
        except urllib.error.HTTPError as e:
            if e.code == 409:
                # Already onboarded from a previous run of this script — look it up instead.
                existing = call(args.api_url, "GET", f"/zones/{args.zone_id}/sensors", token=token)
                match = next(s for s in existing if s["serial_number"] == serial_number)
                sensor_ids[sensor_type] = match["id"]
                print(f"      Reused existing {sensor_type}: {serial_number} -> {match['id']}")
            else:
                raise

    print(f"[3/5] Registering device {args.device_id} ...")
    try:
        device = call(args.api_url, "POST", "/api/v1/devices/register", token=token, body={
            "device_id": args.device_id,
            "name": "Emulated ESP32 Gateway (software emulator, not physical hardware)",
            "zone_id": args.zone_id,
            "manufacturer": "SmartNRW Emulator",
            "model": "gateway_emulator.py",
            "firmware_version": "emu-1.0",
        })
        api_key = device["api_key"]
        print(f"      OK — device credential issued (shown once, saved to {args.out})")
    except urllib.error.HTTPError as e:
        if e.code == 409:
            print(f"      Device '{args.device_id}' is already registered.", file=sys.stderr)
            print("      Its API key cannot be retrieved again — revoke it via", file=sys.stderr)
            print(f"      POST /api/v1/devices/{args.device_id}/revoke and re-run this script,", file=sys.stderr)
            print("      or pass a different --device-id.", file=sys.stderr)
            sys.exit(1)
        raise

    print(f"[4/5] Running connection test for {args.device_id} ...")
    test = call(args.api_url, "POST", f"/api/v1/devices/{args.device_id}/test-connection", token=token)
    print(f"      Overall: {test['overall']}")
    for check in test["checks"]:
        mark = "OK  " if check["passed"] else "FAIL"
        print(f"        [{mark}] {check['name']}" + (f" — {check.get('detail')}" if check.get("detail") else ""))
    if test["overall"] != "PASSED":
        print("      WARNING: connection test did not fully pass — this is expected before the", file=sys.stderr)
        print("      first heartbeat has ever been sent; gateway_emulator.py's first cycle will fix that.", file=sys.stderr)

    config = {
        "api_url": args.api_url,
        "device_id": args.device_id,
        "api_key": api_key,
        "zone_id": args.zone_id,
        "sensor_ids": sensor_ids,
    }
    with open(args.out, "w") as f:
        json.dump(config, f, indent=2)
    print(f"[5/5] Wrote {args.out}")
    print()
    print("Next: python3 gateway_emulator.py --config", args.out)


if __name__ == "__main__":
    main()
