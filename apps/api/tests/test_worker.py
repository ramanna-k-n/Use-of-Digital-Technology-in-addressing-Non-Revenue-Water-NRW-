"""
Background worker (automation) tests. Covers the CORE PROCESSING LOGIC,
which is what's actually testable in an automated way — see
app/workers/analysis_worker.py's module docstring for the honest
limitation on what a multi-hour running process cannot be verified to do
in this environment.
"""
import pytest


async def test_worker_run_with_no_pending_data_processes_nothing(client, admin_headers, seeded_zone_ids):
    r = await client.post("/worker/run-once", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["zones_processed"] == 0


async def test_worker_detects_and_processes_pending_readings(client, admin_headers, seeded_zone_ids):
    """The core automation claim: readings ingested WITHOUT ever calling
    /nrw/calculate or /ai/predict manually still get processed once the
    worker runs."""
    zone_id = seeded_zone_ids["zone_id"]

    r_sim = await client.post(
        f"/data-sources/simulate/{zone_id}",
        params={"hours": 6, "scenario": "normal", "seed": 1},
        headers=admin_headers,
    )
    assert r_sim.status_code == 200

    r_nrw_before = await client.get(f"/nrw/{zone_id}", headers=admin_headers)
    assert len(r_nrw_before.json()) == 0

    r_worker = await client.post("/worker/run-once", headers=admin_headers)
    assert r_worker.status_code == 200
    assert r_worker.json()["zones_processed"] >= 1

    r_nrw_after = await client.get(f"/nrw/{zone_id}", headers=admin_headers)
    assert len(r_nrw_after.json()) == 1


async def test_worker_is_idempotent_on_consecutive_runs(client, admin_headers, seeded_zone_ids):
    """Running the worker twice in a row must not reprocess the same
    window — this is what makes it safe to run on a schedule rather than
    something that duplicates NRW records every cycle."""
    zone_id = seeded_zone_ids["zone_id"]
    await client.post(f"/data-sources/simulate/{zone_id}", params={"hours": 6, "scenario": "normal", "seed": 1}, headers=admin_headers)

    r1 = await client.post("/worker/run-once", headers=admin_headers)
    assert r1.json()["zones_processed"] >= 1

    r2 = await client.post("/worker/run-once", headers=admin_headers)
    this_zone_in_second_run = [x for x in r2.json()["results"] if x["zone_id"] == zone_id]
    assert len(this_zone_in_second_run) == 0

    r_nrw = await client.get(f"/nrw/{zone_id}", headers=admin_headers)
    assert len(r_nrw.json()) == 1  # still exactly one — not duplicated


async def test_worker_is_admin_only(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/auth/register",
        json={"email": "engineer-worker-test2@smartnrw.internal.example", "password": "EngPass123!",
              "full_name": "Eng", "role": "engineer"},
        headers=admin_headers,
    )
    assert r.status_code == 201
    r_login = await client.post("/auth/login", json={"email": "engineer-worker-test2@smartnrw.internal.example", "password": "EngPass123!"})
    eng_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r_forbidden = await client.post("/worker/run-once", headers=eng_headers)
    assert r_forbidden.status_code == 403
