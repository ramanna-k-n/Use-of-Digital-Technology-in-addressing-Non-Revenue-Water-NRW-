"""
NRW calculation tests. The trapezoidal integration math and negative-NRW
data-quality flagging were both verified by hand during development; these
tests encode those same hand-calculations so future changes can't silently
break them without a test failing.
"""
import pytest


async def test_trapezoidal_integration_matches_hand_calculation():
    """Unit-level test of the math itself, no HTTP/DB involved — the
    fastest possible check that this specific function is correct."""
    from datetime import datetime, timedelta
    from app.services.nrw_service import trapezoidal_volume_liters

    t0 = datetime(2026, 1, 1)
    readings = [
        (t0, 1000.0),
        (t0 + timedelta(minutes=10), 1000.0),
        (t0 + timedelta(minutes=20), 900.0),
    ]
    # Segment 1: avg(1000,1000)*10 = 10000
    # Segment 2: avg(1000,900)*10 = 9500
    # Expected total = 19500
    assert abs(trapezoidal_volume_liters(readings) - 19500.0) < 0.001


async def test_trapezoidal_integration_requires_at_least_two_readings():
    from app.services.nrw_service import trapezoidal_volume_liters, InsufficientDataError
    with pytest.raises(InsufficientDataError):
        trapezoidal_volume_liters([(None, 500.0)])
    with pytest.raises(InsufficientDataError):
        trapezoidal_volume_liters([])


async def test_full_nrw_calculation_via_api_matches_hand_calculation(client, admin_headers, seeded_zone_ids):
    """End-to-end: ingest known readings via the real API, trigger
    calculation, confirm the result matches manual calculation exactly —
    the same verification done manually earlier in development, now
    automated."""
    inlet_id = seeded_zone_ids["inlet_sensor_id"]
    zone_id = seeded_zone_ids["zone_id"]

    for rd in [
        {"sensor_id": inlet_id, "value": 1000.0, "unit": "L/min", "recorded_at": "2026-06-01T00:00:00Z"},
        {"sensor_id": inlet_id, "value": 1000.0, "unit": "L/min", "recorded_at": "2026-06-01T00:10:00Z"},
        {"sensor_id": inlet_id, "value": 900.0, "unit": "L/min", "recorded_at": "2026-06-01T00:20:00Z"},
    ]:
        r = await client.post("/readings/water", json=rd, headers=admin_headers)
        assert r.status_code == 201, r.text

    r = await client.post(
        "/readings/consumption",
        json={"zone_id": zone_id, "volume_liters": 15000.0, "recorded_at": "2026-06-01T00:10:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 201

    r = await client.post(
        "/nrw/calculate",
        json={"zone_id": zone_id, "period_start": "2026-06-01T00:00:00Z", "period_end": "2026-06-01T00:20:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    record = r.json()
    assert abs(record["input_volume_liters"] - 19500.0) < 0.01
    assert abs(record["nrw_volume_liters"] - 4500.0) < 0.01
    assert abs(record["nrw_percentage"] - 23.08) < 0.01
    assert record["data_quality_flag"] is False


async def test_negative_nrw_sets_data_quality_flag(client, admin_headers, seeded_zone_ids):
    """Billed consumption exceeding input volume is physically impossible
    and must be flagged, not silently stored as a normal result."""
    inlet_id = seeded_zone_ids["inlet_sensor_id"]
    zone_id = seeded_zone_ids["zone_id"]

    for rd in [
        {"sensor_id": inlet_id, "value": 1000.0, "unit": "L/min", "recorded_at": "2026-06-01T00:00:00Z"},
        {"sensor_id": inlet_id, "value": 900.0, "unit": "L/min", "recorded_at": "2026-06-01T00:20:00Z"},
    ]:
        r = await client.post("/readings/water", json=rd, headers=admin_headers)
        assert r.status_code == 201

    r = await client.post(
        "/readings/consumption",
        json={"zone_id": zone_id, "volume_liters": 500000.0, "recorded_at": "2026-06-01T00:10:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 201

    r = await client.post(
        "/nrw/calculate",
        json={"zone_id": zone_id, "period_start": "2026-06-01T00:00:00Z", "period_end": "2026-06-01T00:20:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    record = r.json()
    assert record["nrw_volume_liters"] < 0
    assert record["data_quality_flag"] is True


async def test_insufficient_readings_returns_422_not_500(client, admin_headers, seeded_zone_ids):
    """A period with fewer than 2 flow readings is a legitimate
    'not enough data yet' outcome, not a server error."""
    r = await client.post(
        "/nrw/calculate",
        json={"zone_id": seeded_zone_ids["zone_id"],
              "period_start": "2030-01-01T00:00:00Z", "period_end": "2030-01-01T01:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_period_end_before_start_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/nrw/calculate",
        json={"zone_id": seeded_zone_ids["zone_id"],
              "period_start": "2026-06-01T12:00:00Z", "period_end": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_period_end_equal_to_start_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/nrw/calculate",
        json={"zone_id": seeded_zone_ids["zone_id"],
              "period_start": "2026-06-01T00:00:00Z", "period_end": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422
