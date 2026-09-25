"""
Simulator, AI prediction, and alert lifecycle tests. Requires a trained
model artifact at MODEL_PATH (see conftest.py) — run
ml/training/generate_dataset.py and ml/training/train_model.py first, or
these tests will fail with a clear 503, not an unrelated error.
"""
import pytest


async def test_simulate_normal_scenario_produces_no_anomaly(client, admin_headers, seeded_zone_ids):
    """Regression test for a real calibration bug found during
    development: an earlier version of the 'normal' scenario generated
    night flow at 60% of daytime flow, far outside the training data's
    normal range, causing even normal simulations to be flagged
    anomalous. This test exists specifically so that regression can't
    reappear silently."""
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "normal", "seed": 1},
        headers=admin_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["nrw_record"]["data_quality_flag"] is False
    assert body["ai_prediction"] is not None
    assert body["ai_prediction"]["anomaly"] is False


async def test_simulate_leak_scenario_produces_anomaly(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "leak", "seed": 1},
        headers=admin_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["nrw_record"]["nrw_percentage"] > 0
    assert body["ai_prediction"]["anomaly"] is True


async def test_chained_demo_calls_on_same_zone_do_not_overlap(client, admin_headers, seeded_zone_ids):
    """Regression test for a real bug found during development: repeated
    demo calls on the same zone originally reused overlapping wall-clock
    windows, producing a physically nonsensical negative NRW on the
    second call."""
    r1 = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 12, "scenario": "normal", "seed": 1}, headers=admin_headers,
    )
    assert r1.status_code == 200
    r2 = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 12, "scenario": "leak", "seed": 2}, headers=admin_headers,
    )
    assert r2.status_code == 200
    assert r2.json()["nrw_record"]["nrw_percentage"] > 0
    assert r2.json()["nrw_record"]["data_quality_flag"] is False

    import datetime as dt
    end1 = dt.datetime.fromisoformat(r1.json()["simulation"]["period_end"])
    start2 = dt.datetime.fromisoformat(r2.json()["simulation"]["period_start"])
    assert start2 >= end1


async def test_invalid_scenario_rejected(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        f"/data-sources/simulate/{seeded_zone_ids['zone_id']}",
        params={"scenario": "earthquake"}, headers=admin_headers,
    )
    assert r.status_code == 422


async def test_leak_prediction_creates_alert(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "leak", "seed": 1}, headers=admin_headers,
    )
    assert r.status_code == 200

    r_alerts = await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)
    assert r_alerts.status_code == 200
    alerts = r_alerts.json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "open"


async def test_normal_prediction_creates_no_alert(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "normal", "seed": 1}, headers=admin_headers,
    )
    assert r.status_code == 200
    r_alerts = await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)
    assert len(r_alerts.json()) == 0


async def test_rerunning_prediction_does_not_duplicate_alert(client, admin_headers, seeded_zone_ids):
    """Regression test for a real bug found during development: the
    original duplicate-alert guard checked prediction.id, which is always
    fresh on every re-run, so it could never actually detect a
    duplicate."""
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "leak", "seed": 1}, headers=admin_headers,
    )
    nrw_record_id = r.json()["nrw_record"]["id"]

    r_dup = await client.post(f"/ai/predict/{nrw_record_id}", headers=admin_headers)
    assert r_dup.status_code == 201

    r_alerts = await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)
    assert len(r_alerts.json()) == 1


async def test_alert_lifecycle_transitions(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "leak", "seed": 1}, headers=admin_headers,
    )
    alert_id = (await client.get(f"/alerts/{seeded_zone_ids['zone_id']}", headers=admin_headers)).json()[0]["id"]

    r1 = await client.post(f"/alerts/{alert_id}/transition", params={"new_status": "acknowledged"}, headers=admin_headers)
    assert r1.status_code == 200 and r1.json()["status"] == "acknowledged"

    r_backwards = await client.post(f"/alerts/{alert_id}/transition", params={"new_status": "open"}, headers=admin_headers)
    assert r_backwards.status_code == 422

    r2 = await client.post(f"/alerts/{alert_id}/transition", params={"new_status": "resolved"}, headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["status"] == "resolved"
    assert r2.json()["resolved_at"] is not None

    r_terminal = await client.post(f"/alerts/{alert_id}/transition", params={"new_status": "acknowledged"}, headers=admin_headers)
    assert r_terminal.status_code == 422


async def test_ai_prediction_discloses_contamination_mode(client, admin_headers, seeded_zone_ids):
    """The deployed model's configuration must be visible in every
    prediction, not something you'd need to inspect source code to
    determine."""
    r = await client.post(
        f"/data-sources/demo/{seeded_zone_ids['zone_id']}",
        params={"hours": 24, "scenario": "normal", "seed": 1}, headers=admin_headers,
    )
    assert r.status_code == 200
    assert "contamination_mode" in r.json()["ai_prediction"]["reasons"]


async def test_csv_import_partial_success(client, admin_headers, seeded_zone_ids):
    inlet_id = seeded_zone_ids["inlet_sensor_id"]
    pressure_id = seeded_zone_ids["pressure_sensor_id"]
    csv_content = (
        "sensor_id,value,unit,recorded_at\n"
        f"{inlet_id},1000.0,L/min,2026-06-05T00:00:00Z\n"
        f"{inlet_id},950.0,L/min,2026-06-05T01:00:00Z\n"
        f"{pressure_id},2.9,L/min,2026-06-05T01:00:00Z\n"  # wrong unit
        f"{inlet_id},-50.0,L/min,2026-06-05T02:00:00Z\n"   # negative
        "not-a-uuid,100.0,L/min,2026-06-05T03:00:00Z\n"    # malformed
    )
    files = {"file": ("test.csv", csv_content, "text/csv")}
    r = await client.post("/data-sources/import-csv", files=files, headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 2
    assert body["failed"] == 3


async def test_csv_import_wrong_columns_rejected_cleanly(client, admin_headers, seeded_zone_ids):
    files = {"file": ("bad.csv", "foo,bar\n1,2\n", "text/csv")}
    r = await client.post("/data-sources/import-csv", files=files, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["imported"] == 0


async def test_simulate_readings_with_a_second_real_sensor_in_zone(client, admin_headers, fresh_zone_id):
    """Regression test for a real bug found during a live end-to-end
    demonstration (not caught by any prior test, because none of them
    provisioned a real/hardware sensor into the same zone the simulator
    also uses): simulate_zone_readings looked up the zone's FLOW_INLET
    and PRESSURE sensors with .scalar_one_or_none(), which raises
    sqlalchemy.exc.MultipleResultsFound the instant a second active
    sensor of that type exists in the zone - a completely legitimate
    situation, since the hardware-emulator provisioning flow
    (POST /zones/{id}/sensors with is_simulated=False, exactly as used
    below) is designed to let a real/emulated device share a zone with
    its original simulated sensors. Confirmed live: this crashed with a
    real HTTP 500 and a MultipleResultsFound traceback. Fixed by adding
    an explicit is_simulated=True filter to both lookups (the function's
    own prior comment already said every sensor it uses should be
    simulated - the query just never enforced it) and switching to
    .scalars().first() as defense in depth. This test creates the exact
    reproducing condition - one simulated flow_inlet/pressure pair plus
    one additional, non-simulated flow_inlet sensor in the same zone -
    and asserts the simulate endpoint succeeds rather than 500s."""
    sim_flow = await client.post(f"/zones/{fresh_zone_id}/sensors", headers=admin_headers,
                                  json={"sensor_type": "flow_inlet", "serial_number": "REGRESSION-SIM-FLOW-01",
                                        "is_simulated": True})
    sim_pressure = await client.post(f"/zones/{fresh_zone_id}/sensors", headers=admin_headers,
                                      json={"sensor_type": "pressure", "serial_number": "REGRESSION-SIM-PRESSURE-01",
                                            "is_simulated": True})
    assert sim_flow.status_code == sim_pressure.status_code == 201

    # The real/hardware-provisioned sensor that triggers the bug: same
    # zone, same sensor_type (FLOW_INLET), but is_simulated=False - this
    # is exactly what provision_demo_gateway.py + gateway_emulator.py (or
    # a real ESP32 registration) produces against a zone that already has
    # its own simulated sensors.
    real_flow = await client.post(f"/zones/{fresh_zone_id}/sensors", headers=admin_headers,
                                   json={"sensor_type": "flow_inlet", "serial_number": "REGRESSION-REAL-FLOW-01",
                                         "is_simulated": False})
    assert real_flow.status_code == 201

    r = await client.post(f"/data-sources/simulate/{fresh_zone_id}",
                           params={"scenario": "leak", "hours": 6, "interval_minutes": 10, "seed": 7},
                           headers=admin_headers)
    assert r.status_code == 200, (
        f"simulate_zone_readings should ignore the non-simulated sensor and "
        f"use only the simulated pair, not crash with MultipleResultsFound; "
        f"got {r.status_code}: {r.text}"
    )
    body = r.json()
    assert body["readings_created"] > 0

    # A related, genuinely different case, checked here rather than
    # assumed: two ACTIVE SIMULATED flow_inlet sensors in the same zone
    # (as opposed to one simulated + one real, which is the actual bug
    # this test targets above). This was NOT the reported failure and is
    # out of this fix's scope, but it's worth verifying rather than
    # guessing what the fix does here. Confirmed by actually running it:
    # .scalars().first() does not raise - it silently picks one row, and
    # since the query has no ORDER BY, which one is not a documented
    # guarantee (observed stable in practice on this DB engine, but that
    # is not the same as a guarantee). Recorded honestly as a known,
    # intentionally out-of-scope simplification rather than silently
    # asserting behavior that was never actually verified.
    dup_sim_flow = await client.post(f"/zones/{fresh_zone_id}/sensors", headers=admin_headers,
                                      json={"sensor_type": "flow_inlet", "serial_number": "REGRESSION-SIM-FLOW-02",
                                            "is_simulated": True})
    assert dup_sim_flow.status_code == 201
    r2 = await client.post(f"/data-sources/simulate/{fresh_zone_id}",
                            params={"scenario": "normal", "hours": 6, "interval_minutes": 10, "seed": 8},
                            headers=admin_headers)
    assert r2.status_code == 200, (
        "documenting actual current behavior, not asserting it is ideal: "
        "two simulated sensors of the same type no longer 500s (the "
        "MultipleResultsFound crash this whole test targets is gone), it "
        "silently proceeds using whichever one the unordered query "
        "returns first"
    )
