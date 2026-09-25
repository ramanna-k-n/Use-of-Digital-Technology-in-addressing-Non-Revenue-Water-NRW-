# SmartNRW — Complete Verification Matrix & Test Strategy

**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Document:** `docs/VERIFICATION-MATRIX.md`  
**Purpose:** Comprehensive verification evidence for the 95-test baseline and acceptance criteria gates for SmartNRW v2 development phases.  
**Status:** BASELINE VERIFIED & ACCEPTANCE GATES DEFINED  

---

## 1. Verified Baseline Test Suite (95/95 Tests)

All 95 tests are located under [`apps/api/tests/`](file:///c:/Users/harsh/Downloads/smart-nrw/apps/api/tests/) and execute against isolated test databases (`smartnrw_test` and Redis DB 1):

### 1.1 Authentication & RBAC (`test_auth.py` — 11 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_correct_login_succeeds` | Valid email/password produces JWT with valid user payload | `PASS` |
| `test_wrong_password_rejected` | Invalid password returns HTTP 401 | `PASS` |
| `test_nonexistent_email_gives_same_error` | Generic error timing prevents user enumeration | `PASS` |
| `test_jwt_subject_is_a_uuid_not_email` | JWT sub claim contains UUID, not PII email | `PASS` |
| `test_me_endpoint_returns_correct_user` | `/auth/me` validates token and returns UserOut | `PASS` |
| `test_garbage_token_rejected_with_401` | Malformed JWT returns HTTP 401 without 500 error | `PASS` |
| `test_missing_token_rejected_on_protected` | Protected routes require Authorization header | `PASS` |
| `test_viewer_cannot_write_readings` | RBAC blocks viewer role from posting telemetry | `PASS` |
| `test_engineer_cannot_register_users` | RBAC restricts user creation to admin role | `PASS` |
| `test_login_rate_limiting_locks_after_five` | Redis sliding window locks IP after 5 failed attempts | `PASS` |
| `test_rate_limit_not_bypassed_by_correct` | Locked IP cannot authenticate even with valid password | `PASS` |

### 1.2 Configuration & Environment Safety (`test_config.py` — 4 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_production_with_placeholder_secret_refuses` | System startup fails if `SECRET_KEY` is unchanged in prod | `PASS` |
| `test_production_with_default_db_url_refuses` | System startup fails if default DB credentials used in prod | `PASS` |
| `test_production_with_real_secret_starts` | Valid production environment starts normally | `PASS` |
| `test_development_with_placeholders_starts` | Development mode allows local defaults for rapid testing | `PASS` |

### 1.3 IoT Devices & Hardware Ingestion (`test_devices.py` — 34 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_register_device_requires_admin` | Only administrators can provision device gateways | `PASS` |
| `test_register_device_rejects_duplicate_id` | Enforces unique `device_id` constraint | `PASS` |
| `test_register_device_unknown_zone_rejected` | Device must be assigned to an existing zone | `PASS` |
| `test_revoked_device_cannot_authenticate` | Revoked credentials immediately rejected | `PASS` |
| `test_missing_device_key_rejected` | `X-Device-Key` header is mandatory for IoT routes | `PASS` |
| `test_garbage_device_key_rejected` | Invalid device keys return HTTP 401 | `PASS` |
| `test_heartbeat_marks_device_online` | Heartbeat updates `last_heartbeat_at` timestamp | `PASS` |
| `test_device_with_no_heartbeat_is_offline` | Inactive devices dynamically report `is_online: false` | `PASS` |
| `test_connection_test_passes_for_healthy` | Gateway diagnostic probe validates end-to-end setup | `PASS` |
| `test_connection_test_fails_for_unregistered` | Diagnostics fail gracefully for unauthenticated devices | `PASS` |
| `test_connection_test_write_probe_leaves_no_residue` | Diagnostic write tests rollback cleanly | `PASS` |
| `test_ingest_normalizes_lps_to_lpm` | Ingestion converts L/s to L/min ($\times 60$) | `PASS` |
| `test_ingest_normalizes_kpa_to_bar` | Ingestion converts kPa to bar ($\div 100$) | `PASS` |
| `test_ingest_rejects_unrecognized_unit` | Invalid units return HTTP 422 validation error | `PASS` |
| `test_ingest_rejects_out_of_range_after_norm` | Normalized values exceeding physical caps rejected | `PASS` |
| `test_ingest_rejects_far_future_timestamp` | Timestamps ahead of server time rejected | `PASS` |
| `test_ingest_tolerates_small_clock_drift` | Gateway clock drift within tolerance is accepted | `PASS` |
| `test_ingest_duplicate_client_reading_id_idempotent`| Retried readings do not duplicate database rows | `PASS` |
| `test_ingest_rejects_sensor_outside_zone` | Device cannot report readings for other zones | `PASS` |
| `test_ingest_rejects_inactive_sensor` | Decommissioned sensors reject incoming telemetry | `PASS` |
| `test_ingest_marks_sensor_faulted_and_recovers` | Bad reading faults sensor; 3 clean reads recover it | `PASS` |
| `test_intermittent_fault_does_not_flap_recovered` | Flapping readings keep sensor flagged faulted | `PASS` |
| `test_ingest_partial_batch_success` | Valid readings in batch persist while bad ones fail | `PASS` |
| `test_ingest_requires_device_auth_not_jwt` | Hardware API enforces device keys, rejecting user JWTs | `PASS` |
| `test_device_endpoint_throttles_same_key` | Excessive gateway calls trigger Redis throttling | `PASS` |
| `test_device_endpoint_throttle_is_per_key` | Throttling one device key does not affect other gateways | `PASS` |
| `test_ingest_consumer_meter_reading_routes_to_consumption` | Consumer readings route to consumption table | `PASS` |
| `test_ingest_batch_call_itself_updates_heartbeat` | Ingesting readings implicitly updates device online state | `PASS` |
| `test_ingest_batch_updates_heartbeat_on_rejection` | Rejections still record that the gateway is alive | `PASS` |
| `test_concurrent_duplicates_resolve_to_one_row` | Race-safe database handling on simultaneous retries | `PASS` |
| `test_create_sensor_requires_admin` | Sensor provisioning is admin-controlled | `PASS` |
| `test_create_sensor_rejects_duplicate_serial` | Sensor serial numbers must be unique | `PASS` |
| `test_create_sensor_unknown_zone_rejected` | Sensor must belong to a valid zone | `PASS` |
| `test_newly_onboarded_sensor_receives_readings` | Newly created sensor immediately ingestible | `PASS` |

### 1.4 Full Chain Integration (`test_full_chain_scenarios.py` — 3 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_full_chain_hardware_leak_to_resolution` | Batch ingest $\rightarrow$ NRW $\rightarrow$ Anomaly $\rightarrow$ Alert $\rightarrow$ Maintenance $\rightarrow$ Resolved | `PASS` |
| `test_full_chain_hardware_normal_produces_no_alert` | Normal water balance produces clean non-anomalous status | `PASS` |
| `test_full_chain_security_scenarios` | Complete end-to-end security boundary validation | `PASS` |

### 1.5 System Health Probes (`test_health.py` — 4 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_health_is_public` | Container liveness check requires no credentials | `PASS` |
| `test_health_db_is_public` | Database connectivity probe is public | `PASS` |
| `test_health_full_requires_authentication` | Operational readiness check rejects unauthenticated callers | `PASS` |
| `test_health_full_works_for_authenticated_user` | Returns independent status for DB, Redis, Worker, AI | `PASS` |

### 1.6 Maintenance Work Orders (`test_maintenance.py` — 7 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_creating_maintenance_task_requires_valid_zone` | Work order must be associated with valid zone | `PASS` |
| `test_maintenance_task_linked_to_alert_acknowledges`| Linking work order automatically moves alert to ACK | `PASS` |
| `test_completing_maintenance_resolves_linked_alert` | Completing work order automatically moves alert to RESOLVED | `PASS` |
| `test_maintenance_invalid_transition_rejected` | Invalid status transitions return HTTP 422 | `PASS` |
| `test_maintenance_terminal_state_rejects_transitions`| Completed/Cancelled tasks cannot be reopened | `PASS` |
| `test_alert_id_from_different_zone_rejected` | Work order cannot link to an alert from another zone | `PASS` |
| `test_viewer_cannot_create_maintenance_task` | RBAC prevents viewer from creating work orders | `PASS` |

### 1.7 Deterministic NRW Math (`test_nrw.py` — 7 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_trapezoidal_integration_matches_hand_calc` | Verifies $\int Q \, dt$ matches exact manual math | `PASS` |
| `test_trapezoidal_integration_requires_at_least_two`| Minimum 2 time samples required for integration | `PASS` |
| `test_full_nrw_calculation_via_api_matches_hand_calc`| API endpoint returns exact verified volume and percentage | `PASS` |
| `test_negative_nrw_sets_data_quality_flag` | Meter drift causing input < consumption sets quality flag | `PASS` |
| `test_insufficient_readings_returns_422` | Sparse readings return 422 error, never unhandled 500 | `PASS` |
| `test_period_end_before_start_rejected` | Validation enforces `period_end > period_start` | `PASS` |
| `test_period_end_equal_to_start_rejected` | Zero-duration accounting window rejected | `PASS` |

### 1.8 AI Anomaly Detection & Simulator (`test_simulator_ai_alerts.py` — 12 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_simulate_normal_produces_no_anomaly` | Normal diurnal simulation produces non-anomalous score | `PASS` |
| `test_simulate_leak_produces_anomaly` | Leak onset simulation triggers Isolation Forest anomaly | `PASS` |
| `test_chained_demo_calls_do_not_overlap` | Consecutive demo simulations cleanly isolate periods | `PASS` |
| `test_invalid_scenario_rejected` | Unknown scenario parameter returns HTTP 422 | `PASS` |
| `test_leak_prediction_creates_alert` | Anomaly prediction automatically raises alert row | `PASS` |
| `test_normal_prediction_creates_no_alert` | Normal prediction does not create alert clutter | `PASS` |
| `test_rerunning_prediction_does_not_duplicate_alert`| Deduplication prevents alert spamming on same anomaly | `PASS` |
| `test_alert_lifecycle_transitions` | Open $\rightarrow$ Acknowledged $\rightarrow$ Resolved state machine | `PASS` |
| `test_ai_prediction_discloses_contamination_mode` | Prediction response exposes whether informed or 5% mode | `PASS` |
| `test_csv_import_partial_success` | Valid rows persist; bad rows report detailed errors | `PASS` |
| `test_csv_import_wrong_columns_rejected_cleanly` | Malformed headers return clean validation response | `PASS` |
| `test_simulate_with_second_real_sensor_in_zone` | Coexistence of simulated and real sensors handled safely | `PASS` |

### 1.9 Physical Input Validation (`test_validation.py` — 9 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_negative_flow_rejected` | Negative flow rates rejected as physically impossible | `PASS` |
| `test_negative_consumption_rejected` | Negative meter consumption rejected | `PASS` |
| `test_absurdly_large_value_rejected` | Values $> 100,000$ rejected to catch telemetry corruption | `PASS` |
| `test_future_timestamp_rejected` | Telemetry timestamped in future rejected | `PASS` |
| `test_unit_mismatch_rejected` | Incompatible units rejected | `PASS` |
| `test_correct_unit_accepted` | Standard units accepted cleanly | `PASS` |
| `test_inactive_sensor_rejected` | Inactive sensor rejected | `PASS` |
| `test_nonexistent_sensor_returns_404` | Non-existent sensor returns HTTP 404 | `PASS` |
| `test_viewer_cannot_ingest_readings` | Viewer role blocked from manual ingestion | `PASS` |

### 1.10 Background Worker Automation (`test_worker.py` — 4 Tests)
| Test Function | Verification Objective | Baseline Status |
| :--- | :--- | :---: |
| `test_worker_run_with_no_data_processes_nothing` | Idle worker loop runs without errors | `PASS` |
| `test_worker_detects_and_processes_pending` | Worker automatically processes zones with fresh readings | `PASS` |
| `test_worker_is_idempotent_on_consecutive_runs` | Duplicate worker cycles do not re-trigger calculations | `PASS` |
| `test_worker_is_admin_only` | Triggering worker cycle via API requires admin role | `PASS` |

---

## 2. Experimental AI Evaluation Results

- **Model:** scikit-learn Isolation Forest (`n_estimators=100`, `random_state=42`)
- **Dataset:** Synthetic dataset of 10,800 records across 60 zones over 180 days.
- **Split:** Zone-held-out (42 training zones / 18 held-out evaluation zones).

| Model Configuration | Precision | Recall | F1 Score | Evaluation Note |
| :--- | :---: | :---: | :---: | :--- |
| **Label-Informed Contamination** ($\gamma = 0.0868$) | 0.9238 | 0.9238 | **0.9238** | Upper benchmark assuming known historical prevalence. |
| **Fixed 5% Contamination** ($\gamma = 0.0500$) | **0.9922** | 0.5695 | 0.7236 | True cold-start setting; near-zero false alarms. |
| **Naive Baseline Rule** ($\text{NRW} > 15\%$) | 0.6677 | **0.9910** | 0.7978 | Domain heuristic; high recall but 110 false alarms. |

---

## 3. Hardware Emulator Verified Metrics

- **Run Parameters:** 8 cycles, leak scenario, 2-cycle simulated uplink drop (cycles 3–4), out-of-range flow injection (cycle 6).
- **Accepted Readings:** 24 valid samples stored in PostgreSQL.
- **Rejected Readings:** 1 out-of-range sample (flow $> 50,000\text{ L/min}$) rejected with HTTP 422.
- **Sensor Fault Transition:** Flow sensor immediately flagged `is_faulted = true`.
- **Outage Buffer Recovery:** 6 queued readings transmitted and ingested upon connection restoration.
- **Heartbeat Recency:** Heartbeat timestamp updated continuously, proving online state.

---

## 4. Phase-by-Phase v2 Acceptance Testing Gates

| Phase | Milestone | Acceptance Criteria Gate |
| :--- | :--- | :--- |
| **Phase 1** | Freeze Baseline & Audit | All 5 specification documents created; 95/95 test baseline certified. |
| **Phase 2** | Auth & Multi-User RBAC | `/auth/signup` creates `PENDING` user; admin approval workflow; `OPERATOR` role enforced across endpoints. |
| **Phase 3** | EPANET Hydraulic Model | `.inp` network model successfully parses; steady-state solver runs and outputs nodal pressures and link flows. |
| **Phase 4** | Hydraulic Scenarios | Leak, valve-closure, and pump-failure scenarios produce deterministic physical head loss. |
| **Phase 5** | Simulation Controller | Scenario clock steps simulation; EPANET outputs map directly to sensor UUIDs and POST to `/readings/batch`. |
| **Phase 6** | Wokwi IoT Gateway | ESP32 circuit runs in Wokwi simulator; displays telemetry on I2C OLED; transmits batch HTTP requests to API. |
| **Phase 7** | Live Telemetry Stream | FastAPI WebSocket endpoint `/ws/live` streams events to frontend with $< 200\text{ms}$ latency. |
| **Phase 8** | Three.js 3D Network | 3D scene renders EPANET pipes/junctions; particle velocity reflects physical flow; click inspects pipe state. |
| **Phase 9** | Operations Console | Redesigned UI with IBM Plex typography; role-aware navigation hiding admin tabs from viewers. |
| **Phase 10** | End-to-End Leak Demo | Full continuous demo: Leak injected $\rightarrow$ EPANET head drops $\rightarrow$ ESP32 posts $\rightarrow$ AI alerts $\rightarrow$ 3D pipe turns red $\rightarrow$ Maintenance resolves. |
