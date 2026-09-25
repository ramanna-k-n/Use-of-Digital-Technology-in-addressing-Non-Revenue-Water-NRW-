"""
Physical-plausibility and sensor-type validation tests — the checks that
prevent a structurally valid but semantically wrong reading (e.g. a
pressure sensor submitting a value labeled "L/min") from silently
corrupting the NRW/AI pipeline.
"""
import pytest


async def test_negative_flow_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inlet_sensor_id"], "value": -50.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_negative_consumption_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/consumption",
        json={"zone_id": seeded_zone_ids["zone_id"], "volume_liters": -100.0,
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_absurdly_large_value_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inlet_sensor_id"], "value": 99999999.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_future_timestamp_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inlet_sensor_id"], "value": 500.0, "unit": "L/min",
              "recorded_at": "2099-01-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_unit_mismatch_rejected(client, admin_headers, seeded_zone_ids):
    """A pressure sensor cannot accept a reading labeled L/min — this is
    the specific gap identified during external review: a physically
    plausible NUMBER with the wrong unit isn't caught by range checks
    alone."""
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["pressure_sensor_id"], "value": 3.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_correct_unit_accepted(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["pressure_sensor_id"], "value": 3.0, "unit": "bar",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 201


async def test_inactive_sensor_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inactive_sensor_id"], "value": 500.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 422


async def test_nonexistent_sensor_returns_404(client, admin_headers, seeded_zone_ids):
    import uuid
    r = await client.post(
        "/readings/water",
        json={"sensor_id": str(uuid.uuid4()), "value": 500.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=admin_headers,
    )
    assert r.status_code == 404


async def test_viewer_cannot_ingest_readings(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/auth/register",
        json={"email": "viewer-validation-test@smartnrw.internal.example", "password": "ViewerPass123!",
              "full_name": "Viewer", "role": "viewer"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    r_login = await client.post("/auth/login", json={"email": "viewer-validation-test@smartnrw.internal.example", "password": "ViewerPass123!"})
    viewer_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inlet_sensor_id"], "value": 500.0, "unit": "L/min",
              "recorded_at": "2026-06-01T00:00:00Z"},
        headers=viewer_headers,
    )
    assert r.status_code == 403
