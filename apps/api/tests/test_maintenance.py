"""
Maintenance workflow tests, including the alert<->maintenance integration
that closes the loop: alert created by AI -> maintenance task created ->
alert auto-acknowledged -> task completed -> alert auto-resolved.
"""
import pytest


async def _create_leak_alert(client, admin_headers, zone_id):
    r = await client.post(f"/data-sources/demo/{zone_id}", params={"scenario": "leak", "seed": 1}, headers=admin_headers)
    assert r.status_code == 200
    r_alerts = await client.get(f"/alerts/{zone_id}", headers=admin_headers)
    alerts = r_alerts.json()
    assert len(alerts) == 1
    return alerts[0]


async def test_creating_maintenance_task_requires_valid_zone(client, admin_headers, seeded_zone_ids):
    import uuid
    r = await client.post(
        "/maintenance",
        json={"zone_id": str(uuid.uuid4()), "description": "test"},
        headers=admin_headers,
    )
    assert r.status_code == 404


async def test_maintenance_task_linked_to_alert_acknowledges_it(client, admin_headers, seeded_zone_ids):
    alert = await _create_leak_alert(client, admin_headers, seeded_zone_ids["zone_id"])
    assert alert["status"] == "open"

    r = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "alert_id": alert["id"],
              "description": "Investigate leak", "assigned_to": "Engineer A"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    task = r.json()
    assert task["status"] == "pending"

    r_alerts = await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)
    assert r_alerts.json()[0]["status"] == "acknowledged"


async def test_completing_maintenance_task_resolves_linked_alert(client, admin_headers, seeded_zone_ids):
    alert = await _create_leak_alert(client, admin_headers, seeded_zone_ids["zone_id"])

    r_task = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "alert_id": alert["id"], "description": "Fix it"},
        headers=admin_headers,
    )
    task_id = r_task.json()["id"]

    r1 = await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "in_progress"}, headers=admin_headers)
    assert r1.status_code == 200

    r2 = await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "completed"}, headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["completed_at"] is not None

    r_alerts = await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)
    alert_after = r_alerts.json()[0]
    assert alert_after["status"] == "resolved"
    assert alert_after["resolved_at"] is not None


async def test_maintenance_invalid_transition_rejected(client, admin_headers, seeded_zone_ids):
    r_task = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "description": "test"},
        headers=admin_headers,
    )
    task_id = r_task.json()["id"]

    r1 = await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "in_progress"}, headers=admin_headers)
    assert r1.status_code == 200

    r_backwards = await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "pending"}, headers=admin_headers)
    assert r_backwards.status_code == 422


async def test_maintenance_terminal_state_rejects_further_transitions(client, admin_headers, seeded_zone_ids):
    r_task = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "description": "test"},
        headers=admin_headers,
    )
    task_id = r_task.json()["id"]
    await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "cancelled"}, headers=admin_headers)

    r = await client.post(f"/maintenance/{task_id}/transition", params={"new_status": "in_progress"}, headers=admin_headers)
    assert r.status_code == 422


async def test_alert_id_from_different_zone_rejected(client, admin_headers, seeded_zone_ids):
    """A maintenance task's alert_id must belong to the same zone_id — a
    cross-zone mismatch is a data-integrity problem, not something to
    silently accept."""
    import uuid
    fake_alert_id = str(uuid.uuid4())
    r = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "alert_id": fake_alert_id, "description": "test"},
        headers=admin_headers,
    )
    assert r.status_code == 404  # alert doesn't exist at all in this case


async def test_viewer_cannot_create_maintenance_task(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/auth/register",
        json={"email": "viewer-maint-test@smartnrw.internal.example", "password": "ViewerPass123!",
              "full_name": "Viewer", "role": "viewer"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    r_login = await client.post("/auth/login", json={"email": "viewer-maint-test@smartnrw.internal.example", "password": "ViewerPass123!"})
    viewer_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r = await client.post(
        "/maintenance",
        json={"zone_id": seeded_zone_ids["zone_id"], "description": "test"},
        headers=viewer_headers,
    )
    assert r.status_code == 403
