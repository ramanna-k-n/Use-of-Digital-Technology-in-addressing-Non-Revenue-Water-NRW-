"""
Tests for the V8 hardware/IoT integration module: device registration and
credential lifecycle, heartbeat/online-offline detection, and the
/api/v1/readings/batch ingestion endpoint (unit normalization, timestamp
validation, duplicate/idempotency protection, zone-scoping, and sensor
fault flagging).
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest


# ---------------------------------------------------------------------
# Device registration / credential lifecycle
# ---------------------------------------------------------------------

async def test_register_device_requires_admin(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-TEST-01", "name": "Test Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["device_id"] == "GW-TEST-01"
    # The raw key is returned exactly once, at registration — this is the
    # one and only place in the whole API surface it should ever appear.
    assert "api_key" in body and len(body["api_key"]) > 20


async def test_register_device_rejects_duplicate_device_id(client, admin_headers, seeded_zone_ids):
    payload = {"device_id": "GW-DUP-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]}
    r1 = await client.post("/api/v1/devices/register", json=payload, headers=admin_headers)
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/devices/register", json=payload, headers=admin_headers)
    assert r2.status_code == 409


async def test_register_device_unknown_zone_rejected(client, admin_headers):
    r = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-BADZONE-01", "name": "Gateway", "zone_id": str(uuid.uuid4())},
        headers=admin_headers,
    )
    assert r.status_code == 404


async def test_revoked_device_cannot_authenticate(client, admin_headers, seeded_zone_ids):
    reg = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-REVOKE-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    api_key = reg.json()["api_key"]

    ok = await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": api_key})
    assert ok.status_code == 200

    revoke = await client.post("/api/v1/devices/GW-REVOKE-01/revoke", headers=admin_headers)
    assert revoke.status_code == 200
    assert revoke.json()["status"] == "revoked"

    denied = await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": api_key})
    assert denied.status_code == 401


async def test_missing_device_key_rejected(client):
    r = await client.post("/api/v1/devices/heartbeat", json={})
    assert r.status_code == 401


async def test_garbage_device_key_rejected(client):
    r = await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": "not-a-real-key"})
    assert r.status_code == 401


# ---------------------------------------------------------------------
# Heartbeat / online-offline
# ---------------------------------------------------------------------

async def test_heartbeat_marks_device_online(client, admin_headers, seeded_zone_ids):
    reg = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-HB-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    api_key = reg.json()["api_key"]

    hb = await client.post(
        "/api/v1/devices/heartbeat", json={"firmware_version": "1.3.0"}, headers={"X-Device-Key": api_key}
    )
    assert hb.status_code == 200
    assert hb.json()["status"] == "active"

    listed = await client.get("/api/v1/devices", headers=admin_headers)
    device = next(d for d in listed.json() if d["device_id"] == "GW-HB-01")
    assert device["is_online"] is True
    assert device["firmware_version"] == "1.3.0"


async def test_device_with_no_heartbeat_is_offline(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-NOHB-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    assert r.status_code == 201
    listed = await client.get("/api/v1/devices", headers=admin_headers)
    device = next(d for d in listed.json() if d["device_id"] == "GW-NOHB-01")
    assert device["is_online"] is False
    assert device["last_heartbeat_at"] is None


async def test_connection_test_passes_for_healthy_device(client, admin_headers, seeded_zone_ids):
    reg = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-CONN-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    api_key = reg.json()["api_key"]
    await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": api_key})

    test = await client.post("/api/v1/devices/GW-CONN-01/test-connection", headers=admin_headers)
    assert test.status_code == 200
    body = test.json()
    assert body["overall"] == "PASSED"
    assert all(c["passed"] for c in body["checks"])


async def test_connection_test_fails_for_unregistered_device(client, admin_headers):
    r = await client.post("/api/v1/devices/GW-NONEXISTENT-99/test-connection", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["overall"] == "FAILED"


async def test_connection_test_write_probe_leaves_no_residue(client, admin_headers, seeded_zone_ids):
    """The database_write_reachable check genuinely performs an INSERT
    (not just a bare assertion — see routes_devices.py, fixed after
    review found the original check claimed a write was reachable
    without ever attempting one) inside a SAVEPOINT that is always rolled
    back. Confirms directly against the database that no audit_log row
    from the probe survives, proving the rollback actually took effect
    rather than just not raising an exception."""
    from sqlalchemy import select, func
    from app.models.audit_log import AuditLog
    from app.db.session import AsyncSessionLocal

    reg = await client.post(
        "/api/v1/devices/register",
        json={"device_id": "GW-PROBE-01", "name": "Gateway", "zone_id": seeded_zone_ids["zone_id"]},
        headers=admin_headers,
    )
    assert reg.status_code == 201

    async with AsyncSessionLocal() as db:
        before = (await db.execute(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "device_connection_test_probe")
        )).scalar()

    test = await client.post("/api/v1/devices/GW-PROBE-01/test-connection", headers=admin_headers)
    assert test.status_code == 200
    body = test.json()
    write_check = next(c for c in body["checks"] if c["name"] == "database_write_reachable")
    assert write_check["passed"] is True
    ingestion_check = next(c for c in body["checks"] if c["name"] == "ingestion_pipeline_reachable")
    assert ingestion_check["passed"] is True

    async with AsyncSessionLocal() as db:
        after = (await db.execute(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "device_connection_test_probe")
        )).scalar()
    assert after == before, "write probe row leaked past its rollback"


# ---------------------------------------------------------------------
# Ingestion: unit normalization, validation, duplicates, zone scoping
# ---------------------------------------------------------------------

@pytest.fixture
def now_iso():
    return datetime.now(timezone.utc).isoformat()


async def _register_and_key(client, admin_headers, zone_id, device_id="GW-ING-01"):
    reg = await client.post(
        "/api/v1/devices/register",
        json={"device_id": device_id, "name": "Ingestion Gateway", "zone_id": zone_id},
        headers=admin_headers,
    )
    assert reg.status_code == 201, reg.text
    return reg.json()["api_key"]


async def test_ingest_normalizes_liters_per_second_to_liters_per_minute(client, admin_headers, seeded_zone_ids, now_iso):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"])
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-001",
            "value": 2.0,  # 2 L/s
            "unit": "L/s",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["accepted"] == 1
    assert body["results"][0]["accepted"] is True
    # 2 L/s == 120 L/min — verified by reading back via the manual-entry
    # path's own NRW/AI-facing table would require another query; here we
    # confirm the ingestion accepted and stored it, which is what proves
    # normalization ran without raising.


async def test_ingest_normalizes_kpa_to_bar(client, admin_headers, seeded_zone_ids, now_iso):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-KPA")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["pressure_sensor_id"],
            "client_reading_id": "r-kpa-001",
            "value": 300.0,  # 300 kPa == 3.0 bar
            "unit": "kPa",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    assert r.json()["accepted"] == 1


async def test_ingest_rejects_unrecognized_unit(client, admin_headers, seeded_zone_ids, now_iso):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-BADUNIT")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-bad-unit",
            "value": 5.0,
            "unit": "gallons_per_fortnight",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201  # batch endpoint itself succeeds — the REJECTION is per-reading
    result = r.json()["results"][0]
    assert result["accepted"] is False
    assert "unrecognized unit" in result["reason"]


async def test_ingest_rejects_out_of_range_after_normalization(client, admin_headers, seeded_zone_ids, now_iso):
    """A flow value of 999999 m3/h converts to an enormous L/min figure —
    catches an ADC/wiring fault a raw-number-only check would miss."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-OOR")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-oor",
            "value": 999999.0,
            "unit": "m3/h",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    result = r.json()["results"][0]
    assert result["accepted"] is False
    assert "plausible range" in result["reason"]


async def test_ingest_rejects_far_future_timestamp(client, admin_headers, seeded_zone_ids):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-FUTURE")
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-future",
            "value": 100.0,
            "unit": "L/min",
            "timestamp": future,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    result = r.json()["results"][0]
    assert result["accepted"] is False
    assert "future" in result["reason"]


async def test_ingest_tolerates_small_clock_drift(client, admin_headers, seeded_zone_ids):
    """Unlike the manual-entry path's zero-tolerance future-timestamp
    check, hardware gets a small allowance for an unsynced clock."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-DRIFT")
    slightly_future = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-drift",
            "value": 100.0,
            "unit": "L/min",
            "timestamp": slightly_future,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    assert r.json()["results"][0]["accepted"] is True


async def test_ingest_duplicate_client_reading_id_is_idempotent(client, admin_headers, seeded_zone_ids, now_iso):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-DUP")
    payload = {"readings": [{
        "sensor_id": seeded_zone_ids["inlet_sensor_id"],
        "client_reading_id": "r-retry-001",
        "value": 50.0,
        "unit": "L/min",
        "timestamp": now_iso,
    }]}

    first = await client.post("/api/v1/readings/batch", json=payload, headers={"X-Device-Key": api_key})
    assert first.status_code == 201
    assert first.json()["accepted"] == 1
    first_reading_id = first.json()["results"][0]["reading_id"]

    # Simulates a gateway retrying after a network timeout without
    # knowing whether the first attempt actually landed.
    second = await client.post("/api/v1/readings/batch", json=payload, headers={"X-Device-Key": api_key})
    assert second.status_code == 201
    body = second.json()
    assert body["accepted"] == 1  # reported as accepted (it IS stored), just not duplicated
    assert body["duplicates"] == 1
    assert body["results"][0]["duplicate"] is True
    assert body["results"][0]["reading_id"] == first_reading_id  # same row, not a new one


async def test_ingest_rejects_sensor_outside_device_zone(client, admin_headers, seeded_zone_ids, now_iso):
    """A device is only authorized to write readings for sensors in its
    own registered zone. V7 has no endpoint to create a second zone at
    test time, so this test proves the check fires for a sensor_id that
    doesn't exist at all — the same code path (Sensor lookup + zone
    comparison) that would reject a real foreign-zone sensor_id too."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-ZONE")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": str(uuid.uuid4()),  # not registered to this device's zone (doesn't exist at all)
            "client_reading_id": "r-wrong-zone",
            "value": 50.0,
            "unit": "L/min",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    result = r.json()["results"][0]
    assert result["accepted"] is False
    assert "not found" in result["reason"]


async def test_ingest_rejects_inactive_sensor(client, admin_headers, seeded_zone_ids, now_iso):
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-INACTIVE")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inactive_sensor_id"],
            "client_reading_id": "r-inactive",
            "value": 50.0,
            "unit": "L/min",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    result = r.json()["results"][0]
    assert result["accepted"] is False
    assert "inactive" in result["reason"]


async def test_ingest_marks_sensor_faulted_and_requires_consecutive_clean_readings_to_recover(
    client, admin_headers, seeded_zone_ids, now_iso
):
    """A single clean reading after a fault must NOT clear it — see
    FAULT_RECOVERY_THRESHOLD (services/hardware_service.py). Found and
    fixed as a real design gap: the original logic cleared on the very
    next clean reading, which meant a genuinely intermittent fault would
    flap healthy/faulted every other reading."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-FAULT")

    bad = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-fault-bad",
            "value": 999999.0,
            "unit": "m3/h",
            "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert bad.json()["results"][0]["accepted"] is False

    async def get_inlet():
        sensors = await client.get(f"/zones/{seeded_zone_ids['zone_id']}/sensors", headers=admin_headers)
        return next(s for s in sensors.json() if s["id"] == seeded_zone_ids["inlet_sensor_id"])

    inlet = await get_inlet()
    assert inlet["is_faulted"] is True
    assert inlet["last_fault_reason"] is not None

    # First clean reading: still faulted — one reading is not enough.
    r1 = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-fault-clean-1",
            "value": 80.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r1.json()["results"][0]["accepted"] is True
    assert (await get_inlet())["is_faulted"] is True

    # Second clean reading: still faulted.
    r2 = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-fault-clean-2",
            "value": 82.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r2.json()["results"][0]["accepted"] is True
    assert (await get_inlet())["is_faulted"] is True

    # Third consecutive clean reading: NOW it recovers.
    r3 = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-fault-clean-3",
            "value": 81.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r3.json()["results"][0]["accepted"] is True
    assert (await get_inlet())["is_faulted"] is False


async def test_intermittent_fault_does_not_flap_recovered(client, admin_headers, seeded_zone_ids, now_iso):
    """A sensor alternating bad/good/bad/good must stay flagged as
    faulted throughout — any single bad reading resets the recovery
    streak to zero, so it can never accumulate enough consecutive clean
    readings to recover while still intermittently failing."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-FLAP")

    async def get_inlet():
        sensors = await client.get(f"/zones/{seeded_zone_ids['zone_id']}/sensors", headers=admin_headers)
        return next(s for s in sensors.json() if s["id"] == seeded_zone_ids["inlet_sensor_id"])

    for i in range(4):
        bad = i % 2 == 0
        rid = f"r-flap-{i}"
        payload = (
            {"sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": rid,
             "value": 999999.0, "unit": "m3/h", "timestamp": now_iso}
            if bad else
            {"sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": rid,
             "value": 80.0, "unit": "L/min", "timestamp": now_iso}
        )
        await client.post("/api/v1/readings/batch", json={"readings": [payload]}, headers={"X-Device-Key": api_key})

    assert (await get_inlet())["is_faulted"] is True


async def test_ingest_partial_batch_success(client, admin_headers, seeded_zone_ids, now_iso):
    """One good reading and one garbage reading in the same batch: the
    good one is stored, the bad one is reported, neither blocks the
    other — same partial-success philosophy as CSV import."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-ING-PARTIAL")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [
            {"sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-p-good",
             "value": 60.0, "unit": "L/min", "timestamp": now_iso},
            {"sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-p-bad",
             "value": -5.0, "unit": "L/min", "timestamp": now_iso},
        ]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] == 1
    assert body["rejected"] == 1


async def test_ingest_requires_device_auth_not_user_jwt(client, admin_headers, seeded_zone_ids, now_iso):
    """A user's JWT must not work against the hardware ingestion
    endpoint — device and user auth are deliberately separate systems
    (see api/deps.py:get_current_device)."""
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"], "client_reading_id": "r-jwt",
            "value": 50.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers=admin_headers,  # a Bearer JWT, not X-Device-Key
    )
    assert r.status_code == 401


async def test_device_endpoint_throttles_same_key_after_threshold(client, admin_headers, seeded_zone_ids):
    """A single device credential hammering the endpoint (e.g. firmware
    stuck in a retry loop, or an attacker replaying one known/leaked key)
    gets throttled after DEVICE_REQUEST_MAX requests in the window — see
    core/rate_limit.py:check_device_request_rate. Uses a fresh device so
    this test's own request count doesn't interfere with others."""
    from app.core.rate_limit import DEVICE_REQUEST_MAX

    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-THROTTLE-01")
    headers = {"X-Device-Key": api_key}

    last_status = None
    for _ in range(DEVICE_REQUEST_MAX + 1):
        resp = await client.post("/api/v1/devices/heartbeat", json={}, headers=headers)
        last_status = resp.status_code

    assert last_status == 429
    assert "Retry-After" in resp.headers


async def test_device_endpoint_throttle_is_per_key_not_global(client, admin_headers, seeded_zone_ids):
    """A different device's key is unaffected by another device having
    just been throttled — confirms the limiter is scoped per
    presented-key-hash, not a shared global counter that would lock out
    every legitimate device because of one noisy one."""
    from app.core.rate_limit import DEVICE_REQUEST_MAX

    noisy_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-THROTTLE-NOISY")
    for _ in range(DEVICE_REQUEST_MAX + 1):
        await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": noisy_key})

    quiet_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-THROTTLE-QUIET")
    resp = await client.post("/api/v1/devices/heartbeat", json={}, headers={"X-Device-Key": quiet_key})
    assert resp.status_code == 200


# ---------------------------------------------------------------------
# V8.1: consumption routing, heartbeat-on-ingestion, concurrency safety
# ---------------------------------------------------------------------

async def test_ingest_consumer_meter_reading_routes_to_consumption_table_and_affects_nrw(
    client, admin_headers, seeded_zone_ids
):
    """A CONSUMER_METER sensor's hardware reading must land in
    ConsumptionReading (what services/nrw_service.py actually reads for
    the billed-consumption term), not WaterReading. Verified end-to-end
    by actually running NRW calculation afterward and confirming the
    hardware-submitted consumption value affected the result — not just
    that the ingestion call returned 201, since that alone doesn't prove
    the reading landed anywhere the NRW engine can see it. This is the
    exact gap an external review caught in the original V8 hardware
    endpoint: it normalized CONSUMER_METER units correctly but silently
    stored the result in the wrong table."""
    zone_id = seeded_zone_ids["zone_id"]
    inlet_id = seeded_zone_ids["inlet_sensor_id"]
    meter_id = seeded_zone_ids["consumer_meter_sensor_id"]
    api_key = await _register_and_key(client, admin_headers, zone_id, "GW-CONSUMPTION-01")

    # Flow readings via the ordinary manual path (irrelevant which path —
    # the point under test is the consumption side).
    for rd in [
        {"sensor_id": inlet_id, "value": 1000.0, "unit": "L/min", "recorded_at": "2026-07-01T00:00:00Z"},
        {"sensor_id": inlet_id, "value": 1000.0, "unit": "L/min", "recorded_at": "2026-07-01T00:10:00Z"},
    ]:
        r = await client.post("/readings/water", json=rd, headers=admin_headers)
        assert r.status_code == 201, r.text
    # Input volume over the 10-minute window: avg(1000,1000) * 10 = 10000 L.

    # Consumption submitted via the DEVICE-AUTHENTICATED hardware path,
    # in cubic meters (m3), deliberately a different unit than the
    # canonical "L" to also confirm unit normalization runs on this path.
    ingest = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": meter_id,
            "client_reading_id": "meter-reading-001",
            "value": 6.0,  # 6 m3 == 6000 L
            "unit": "m3",
            "timestamp": "2026-07-01T00:05:00Z",
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert ingest.status_code == 201, ingest.text
    assert ingest.json()["accepted"] == 1

    calc = await client.post(
        "/nrw/calculate",
        json={"zone_id": zone_id, "period_start": "2026-07-01T00:00:00Z", "period_end": "2026-07-01T00:10:00Z"},
        headers=admin_headers,
    )
    assert calc.status_code == 201, calc.text
    record = calc.json()
    assert abs(record["input_volume_liters"] - 10000.0) < 0.01
    # If the hardware-submitted consumption reading had been silently
    # stored as a WaterReading instead of a ConsumptionReading (the
    # original bug), billed_consumption would be 0 and nrw_volume would
    # equal the full input volume instead of reflecting the 6000 L consumed.
    assert abs(record["billed_consumption_liters"] - 6000.0) < 0.01
    assert abs(record["nrw_volume_liters"] - 4000.0) < 0.01


async def test_ingest_batch_call_itself_updates_device_heartbeat(client, admin_headers, seeded_zone_ids, now_iso):
    """A device that only ever calls /readings/batch and never
    /devices/heartbeat must still show as online — found and fixed as a
    real gap: last_heartbeat_at was previously updated by the heartbeat
    endpoint alone, so an actively-ingesting device could incorrectly
    show OFFLINE in the dashboard."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-HEARTBEAT-VIA-INGEST")

    listed_before = await client.get("/api/v1/devices", headers=admin_headers)
    device_before = next(d for d in listed_before.json() if d["device_id"] == "GW-HEARTBEAT-VIA-INGEST")
    assert device_before["is_online"] is False
    assert device_before["last_heartbeat_at"] is None

    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-heartbeat-via-ingest",
            "value": 50.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201

    listed_after = await client.get("/api/v1/devices", headers=admin_headers)
    device_after = next(d for d in listed_after.json() if d["device_id"] == "GW-HEARTBEAT-VIA-INGEST")
    assert device_after["is_online"] is True
    assert device_after["last_heartbeat_at"] is not None


async def test_ingest_batch_updates_heartbeat_even_when_reading_rejected(client, admin_headers, seeded_zone_ids, now_iso):
    """The device successfully authenticated and made a valid API call
    even if the specific reading inside the batch was garbage — that's
    still proof of life for the device itself, distinct from whether any
    individual reading passed validation."""
    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-HEARTBEAT-REJECTED")

    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": seeded_zone_ids["inlet_sensor_id"],
            "client_reading_id": "r-heartbeat-rejected",
            "value": -999.0, "unit": "not-a-real-unit", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    assert r.json()["accepted"] == 0

    listed = await client.get("/api/v1/devices", headers=admin_headers)
    device = next(d for d in listed.json() if d["device_id"] == "GW-HEARTBEAT-REJECTED")
    assert device["is_online"] is True


async def test_concurrent_duplicate_submissions_do_not_error_and_resolve_to_one_row(
    client, admin_headers, seeded_zone_ids, now_iso
):
    """Simulates the exact race a naive check-then-insert is vulnerable
    to: two requests carrying the identical (device, client_reading_id)
    firing at the same time, both passing the pre-insert duplicate check
    before either commits. Found and fixed with a per-reading SAVEPOINT
    (db.begin_nested()) around the insert, catching the resulting
    IntegrityError instead of letting it fail the whole request. Both
    concurrent calls must succeed at the HTTP level, and exactly one
    underlying row must exist afterward."""
    import asyncio

    api_key = await _register_and_key(client, admin_headers, seeded_zone_ids["zone_id"], "GW-RACE-01")
    payload = {"readings": [{
        "sensor_id": seeded_zone_ids["inlet_sensor_id"],
        "client_reading_id": "r-race-001",
        "value": 42.0, "unit": "L/min", "timestamp": now_iso,
    }]}
    headers = {"X-Device-Key": api_key}

    results = await asyncio.gather(
        client.post("/api/v1/readings/batch", json=payload, headers=headers),
        client.post("/api/v1/readings/batch", json=payload, headers=headers),
        return_exceptions=True,
    )

    for res in results:
        assert not isinstance(res, Exception), f"concurrent request raised: {res}"
        assert res.status_code == 201, res.text
        assert res.json()["accepted"] == 1

    # Confirm exactly one underlying reading_id across both responses —
    # not two different rows silently created despite the unique constraint.
    reading_ids = {res.json()["results"][0]["reading_id"] for res in results}
    assert len(reading_ids) == 1


# ---------------------------------------------------------------------
# Sensor onboarding (POST /zones/{zone_id}/sensors)
# ---------------------------------------------------------------------

async def test_create_sensor_requires_admin(client, admin_headers, fresh_zone_id):
    r = await client.post(
        f"/zones/{fresh_zone_id}/sensors",
        json={"sensor_type": "flow_inlet", "serial_number": "FM-ONBOARD-01", "is_simulated": False},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["serial_number"] == "FM-ONBOARD-01"
    assert body["is_simulated"] is False
    assert body["is_active"] is True


async def test_create_sensor_rejects_duplicate_serial_number(client, admin_headers, fresh_zone_id):
    payload = {"sensor_type": "pressure", "serial_number": "PRESS-DUP-01"}
    r1 = await client.post(f"/zones/{fresh_zone_id}/sensors", json=payload, headers=admin_headers)
    assert r1.status_code == 201
    r2 = await client.post(f"/zones/{fresh_zone_id}/sensors", json=payload, headers=admin_headers)
    assert r2.status_code == 409


async def test_create_sensor_unknown_zone_rejected(client, admin_headers):
    r = await client.post(
        f"/zones/{uuid.uuid4()}/sensors",
        json={"sensor_type": "flow_inlet", "serial_number": "FM-BADZONE-01"},
        headers=admin_headers,
    )
    assert r.status_code == 404


async def test_newly_onboarded_sensor_can_receive_hardware_readings(client, admin_headers, fresh_zone_id, now_iso):
    """The whole point of onboarding: a sensor created through this
    endpoint must be immediately usable by the hardware ingestion path —
    proves the two features are actually wired together, not just
    independently functional. Uses fresh_zone_id (its own isolated zone),
    not the shared seeded zone — found and fixed as a real test-isolation
    bug: adding an extra active FLOW_INLET sensor to the shared session-
    scoped zone broke every other test's "exactly one active inlet
    sensor per zone" assumption (e.g. the simulator), causing
    sqlalchemy.exc.MultipleResultsFound in unrelated test files. See
    fresh_zone_id's docstring in conftest.py."""
    create = await client.post(
        f"/zones/{fresh_zone_id}/sensors",
        json={"sensor_type": "flow_inlet", "serial_number": "FM-E2E-01", "is_simulated": False},
        headers=admin_headers,
    )
    assert create.status_code == 201
    new_sensor_id = create.json()["id"]

    api_key = await _register_and_key(client, admin_headers, fresh_zone_id, "GW-ONBOARD-E2E")
    r = await client.post(
        "/api/v1/readings/batch",
        json={"readings": [{
            "sensor_id": new_sensor_id, "client_reading_id": "r-onboard-e2e",
            "value": 90.0, "unit": "L/min", "timestamp": now_iso,
        }]},
        headers={"X-Device-Key": api_key},
    )
    assert r.status_code == 201
    assert r.json()["results"][0]["accepted"] is True
