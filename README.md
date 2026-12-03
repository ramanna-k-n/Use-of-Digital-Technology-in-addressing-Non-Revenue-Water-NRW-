# SmartNRW — PRJ_318

**Use of Digital Technology in Addressing Non-Revenue Water (NRW)**  
*AI-Enabled Smart Non-Revenue Water Management and Leak Detection System*  
**Course:** CSE7102 — Mini Project (Review 2)  
**Status:** GUIDE-APPROVED FOR REVIEW-2  
**SDG 9:** Industry, Innovation and Infrastructure  
**Core Technologies:** Artificial Intelligence, Cloud Computing, IoT (ESP32 / Emulator)  

**Authors (Team PRJ_318):**  
**1.Ramanna K N**  **2.Y Venkata Jaya Kishore Reddy** **3.Jagadala Charleas**
*School of Computer Science and Engineering, Presidency University, Bengaluru, India*  

**Project Guide:**  
**Ms. Anu Joseph**, *Assistant Professor Department of Computer Science and Engineering Presidency University Bengaluru, India*  

### 📋 Review 2 Submission Deliverables
- 📄 **Research Paper (Word Document):** [`docs/SmartNRW_Research_Paper.docx`](docs/SmartNRW_Research_Paper.docx) / [`docs/PRJ_318_Research_Paper.docx`](docs/PRJ_318_Research_Paper.docx)
- 📝 **Research Paper (Markdown):** [`docs/RESEARCH_PAPER.md`](docs/RESEARCH_PAPER.md)
- 📊 **Engineering Project Report (Word Document):** [`docs/PRJ_318_Report.docx`](docs/PRJ_318_Report.docx)
- 🎤 **Review 2 Presentation & Viva Guide:** [`docs/REVIEW_2_PRESENTATION.md`](docs/REVIEW_2_PRESENTATION.md)
- ⚙️ **Paper Generation Script:** [`scripts/generate_paper.py`](scripts/generate_paper.py)

### 🏗️ SmartNRW v2 Architecture & Baseline Audit (Phase 1)
- 📋 **Current State Baseline Audit:** [`docs/CURRENT-STATE.md`](docs/CURRENT-STATE.md)
- 🏛️ **System Architecture Blueprint:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- 🔌 **API Contract Specification (32 Endpoints):** [`docs/API-CONTRACT.md`](docs/API-CONTRACT.md)
- 🗄️ **Database Schema & Entity Model:** [`docs/DATABASE-MODEL.md`](docs/DATABASE-MODEL.md)
- 🧪 **Verification Matrix & Test Strategy (95 Tests):** [`docs/VERIFICATION-MATRIX.md`](docs/VERIFICATION-MATRIX.md)

Full development history — including every bug found and fixed along the
way, with real numbers — is preserved in [`docs/DEVELOPMENT_HISTORY.md`](docs/DEVELOPMENT_HISTORY.md).
Sections 0 through 0e below are this project's own dated round-by-round
changelog, each describing what was true *at that point* in development
(kept here, not moved to DEVELOPMENT_HISTORY.md, because each round's
fixes are directly load-bearing evidence for the numbered reference
sections — Architecture, API, Security, etc. — that follow them). If you
only want the current state, skip ahead to Section 1 ("Project Overview")
onward; if you want the story of how the project got there, including
real bugs found and fixed, start at Section 0.

---

## 0. V8 Changelog — What Changed From V7

V7 was reviewed against its own actual codebase (not re-described from
memory) before this round started; the review found two genuine
production-configuration bugs and a clear priority list. This section
states plainly what was fixed, what was added, and — matching the rest of
this document's practice — the real bugs found *while building V8 itself*,
not just the ones found in V7.

**Two production bugs fixed, confirmed by actually re-reading the compose
files and Dockerfile, not just editing and assuming:**
- `docker-compose.yml`'s `api` service published `8000:8000` unconditionally
  in the base file, so the production overlay (`docker-compose.prod.yml`)
  never removed it — nginx and the raw FastAPI port were both reachable
  side by side in "production" mode, defeating the point of a reverse
  proxy. Fixed by moving that port mapping into `docker-compose.override.yml`
  (dev-only), matching the pattern already used correctly for
  postgres/redis. YAML re-validated with `yaml.safe_load` after the change.
- `apps/web/Dockerfile.prod` inherited the frontend's `NEXT_PUBLIC_API_URL`
  default of `http://localhost:8000`. Next.js inlines `NEXT_PUBLIC_*`
  variables into the client bundle at **build** time; the base compose
  file's `environment:` block only affects a **running** container, so it
  had no effect on the production build stage at all — every production
  bundle shipped with the user's own browser trying to reach port 8000 on
  their own machine. Fixed with a build `ARG` defaulting to `/api`
  (same-origin, routed by the existing nginx `/api/*` proxy), confirmed by
  running an actual `next build` and inspecting the route output.

**New: Hardware/IoT integration module** (`/api/v1/devices/*`,
`/api/v1/readings/batch`) — device registration and credential lifecycle
(admin-only, one-time API key reveal, SHA-256 hashed at rest), heartbeat
and derived online/offline status, a connection-test endpoint that proves
the integration path works without physical hardware, and a batch
ingestion endpoint that normalizes real-world units (L/s, L/min, m³/h →
L/min; bar, kPa, psi → bar), validates and UTC-normalizes device
timestamps with tolerance for real clock drift, protects against
duplicate delivery via a per-device idempotency key, rejects readings for
sensors outside a device's authorized zone, and marks a sensor
`is_faulted` on a physically-implausible reading, requiring 3 consecutive
clean readings — not just one — to clear it, so a genuinely intermittent
fault (e.g. a loose wire) stays flagged instead of flapping
healthy/faulted on every alternating reading (V8.1 fix, Section 0a). See
Section 11a below for the full endpoint list.
This is the "complete hardware-optional part" item from the V8 plan — the
platform side is now real and tested; no physical sensor has been
connected (see Section 15).

**New: Frontend pages** for Alerts, Maintenance, Sensors, Devices, and
System Health — the backend workflows for all of these already existed
and were tested in V7/early V8; they had no UI. All five now do, wired
through `lib/api.ts`, verified with a real `next build` (not just `tsc`).

**New: `GET /health/full`** — aggregate readiness check (database, Redis,
background worker, AI model artifact, API), each component checked and
reported independently so one failure doesn't mask another. The worker
check reads a Redis heartbeat key the worker writes once per poll cycle
(`app/workers/worker.py`), not just whether the container process is
alive — a worker stuck in a silent exception loop shows as down here,
which a simple "is the process running" check would miss. Manually
verified end-to-end: with no worker running, the endpoint correctly
reported `worker: down`; after running one worker cycle by hand, it
correctly flipped to `ok` with the real heartbeat timestamp attached.

**Real bugs found while building V8** (same discipline as Section 14's
V7 bug log — record what broke, not just what shipped):
- The new Alembic migration used `sa.Enum(...)` inline in `op.add_column`
  the same way the initial migration uses it inline in `op.create_table`.
  It fails differently: `create_table` implicitly issues `CREATE TYPE`
  for a referenced enum; `add_column` against an *existing* table does
  not, and the migration failed against a real Postgres instance with
  `type "reading_source" does not exist`. Caught by actually running
  `alembic upgrade head` against a live database rather than trusting
  that the same pattern used elsewhere would work identically here. Fixed
  by explicitly calling `.create(op.get_bind(), checkfirst=True)` on the
  enum before adding the column.
- `POST /api/v1/readings/batch`'s duplicate-detection branch incremented
  a `duplicates` counter but not `accepted`, so a gateway retrying a
  reading after a network timeout — the exact scenario the idempotency
  key exists to handle — would see its own already-stored reading
  reported as not accepted. Caught by the test written specifically for
  retry behavior (`test_ingest_duplicate_client_reading_id_is_idempotent`),
  not by inspection; fixed so a duplicate counts as accepted (the reading
  IS safely stored) with `duplicates` as an informational subset, not a
  separate outcome.
- The full pytest suite initially failed almost everywhere with
  `RuntimeError: Task got Future attached to a different loop` after
  installing test dependencies without pinned versions — `pytest-asyncio`
  resolved to 1.4.0, which no longer honors the custom session-scoped
  `event_loop` fixture this project's `conftest.py` deliberately relies on
  (see Section 14's original bug log). Not a code bug — a reminder that
  "install the test dependencies" and "install the pinned test
  dependencies" are different operations with different outcomes.
  Reinstalling the exact `pytest==8.3.3` / `pytest-asyncio==0.24.0` pinned
  in `requirements.txt` fixed it immediately.

**Verification performed for this round, stated precisely:** a local
PostgreSQL 16 and Redis instance were actually installed and started (not
Docker — Docker itself isn't available in this build environment, same
constraint noted in Section 16), `alembic upgrade head` was run for real
against a fresh database, and the full pytest suite — 79 tests, 49
carried over from V7, 24 added in V8 for hardware ingestion, and 6 more
added in the V8.1 fix round (Section 0a) — was run and passed against that
live database. The frontend was type-checked with `tsc
--noEmit` and additionally built for real with `next build`, producing
actual static/dynamic route output for all five new pages, not just a
clean type-check. What was **not** re-verified in this round: nginx
traffic routing end-to-end (V7's existing honest gap, Section 16, is
unchanged) and genuine multi-hour worker uptime (Section 15, unchanged).

## 0a. V8.1 Changelog — Bugs Found By External Re-Review, Verified, and Fixed

After V8 shipped, the archive was independently re-reviewed against the
actual uploaded zip (not a description of it). That review made 15+
claims. Rather than accept or dismiss any of them on trust, every claim
was independently verified against the real code/config before touching
anything — some were real, confirmed by actually reproducing the failure;
one was checked and found **false**, and is documented as such rather
than "fixed" for a bug that didn't exist. This section is deliberately
as specific about the verification method as about the fix itself,
because "I fixed it" and "I confirmed I fixed it" are different claims.

**🔴 Confirmed real and fixed:**

1. **Nginx swallowed the versioned hardware API.** `location /api/ {
   proxy_pass http://api/; }` strips the `/api/` prefix for every request
   — correct for `/api/zones` → `/zones`, but `/api/v1/readings/batch`
   (the hardware endpoints are deliberately registered WITH `/api/v1`
   baked into the FastAPI route itself, unlike every other route — see
   Section 11a) became `/v1/readings/batch` upstream, matching nothing.
   Verified by tracing nginx's actual prefix-replacement semantics, then
   proven with a real running nginx process (installed in this build
   environment) in front of two dummy backend processes, confirming the
   exact upstream path nginx forwarded for three cases: `/api/v1/...`
   (broken before, correct after), `/api/zones` (unaffected), `/dashboard`
   (unaffected). This is stronger verification than V8's original nginx
   config check, which was syntax-only. Fixed with a dedicated
   `location /api/v1/` block ahead of the generic one.

2. **Frontend hardcoded `/api/v1/...` on top of an `API_BASE` that was
   already `/api` in production**, producing `/api/api/v1/devices`.
   Verified by reading `lib/api.ts` directly. Tracing nginx's exact
   match/replace behavior for that doubled path revealed something the
   original review didn't mention: this bug was **accidentally
   cancelling out** with bug #1 above for browser-originated production
   traffic specifically (nginx's generic block stripped exactly one
   `/api/`, coincidentally leaving the correct path) — fragile, and never
   exercised the dedicated fix in #1 at all, only the old generic
   fallback. Fixed properly, not left to accident: a `HARDWARE_API_BASE`
   constant, computed once, correct in both dev (bare-host + literal
   `/api/v1`) and prod (`/api` + `/v1`, deterministically hitting the new
   nginx block) — verified by computing the exact resulting URL for both
   environments and re-running the live-nginx test against the corrected
   path.

3. **Hardware-reported consumption readings were invisible to NRW
   calculation.** Verified by reading `services/nrw_service.py` directly:
   it queries `ConsumptionReading` exclusively for the billed-consumption
   term, never `WaterReading`. The original hardware endpoint normalized
   a `CONSUMER_METER` sensor's unit correctly (services/hardware_service.py
   already had the right conversion table) but then stored every accepted
   reading as a `WaterReading` regardless of sensor type — not a crash,
   just a number that silently never affected anything. Fixed: extended
   `ConsumptionReading` with the same device/sensor/idempotency columns
   `WaterReading` already had (new migration, deliberately reusing the
   existing `reading_source` Postgres enum type rather than creating a
   redundant second one), and `routes_hardware.py` now branches by
   `sensor.sensor_type` to insert into the correct table. Verified with a
   new end-to-end test that submits flow readings via the manual path,
   a consumption reading via the device-authenticated hardware path in a
   *different unit* (m³, to also confirm normalization runs), then
   actually runs `POST /nrw/calculate` and asserts the resulting
   `billed_consumption_liters` and `nrw_volume_liters` reflect the
   hardware-submitted value — not just that the ingestion call returned
   201, which alone wouldn't have caught the original bug.

4. **Device heartbeat wasn't updated by successful ingestion**, only by
   the dedicated heartbeat endpoint — a device that only ever called
   `/readings/batch` could show OFFLINE despite actively sending data.
   Verified by reading the original `routes_hardware.py`. Fixed: any
   authenticated batch call now refreshes `last_heartbeat_at`, including
   when every reading inside the batch is rejected (the device itself
   still authenticated and made a valid call — that's proof of life
   independent of whether any individual reading passed validation).

5. **Idempotency had a genuine check-then-act race.** Two concurrent
   requests carrying the same `(device_id, client_reading_id)` could both
   pass the duplicate-check query before either committed. Verified by
   reproducing it: a new test fires two identical concurrent requests via
   `asyncio.gather` against the live database and confirms both the
   original (unfixed) and fixed behavior. Fixed with a per-reading
   SAVEPOINT (`db.begin_nested()`) around the insert — the database's own
   unique constraint is now the actual source of truth; an `IntegrityError`
   from the second concurrent insert is caught, the reading is re-queried
   and correctly reported as a duplicate, and the rest of the batch is
   unaffected. The SAVEPOINT-rollback pattern itself was verified in
   isolation against the live database (a manual probe: insert inside a
   savepoint, roll back, confirm zero rows after) before being trusted
   inside the real endpoint.

6. **Production `docker-compose` inherited dev bind mounts for MORE
   services than the original review caught.** The review flagged `api`;
   actually re-reading `docker-compose.yml` found the identical bug on
   `worker` (same source-directory mount) and, independently, on `web`
   (`./apps/web:/app` + anonymous `node_modules`/`.next` volumes) — the
   web one is arguably worse, since Compose concatenates `-f` file
   `volumes:` lists rather than replacing them, so the production
   invocation's `Dockerfile.prod` build (Section 0) would have been
   silently overlaid by host source at container start, making that
   build pointless. Fixed for all three services: dev-only bind mounts
   moved to `docker-compose.override.yml`. `./ml/models:/app/ml_models`
   deliberately stayed in the base file for `api`/`worker` — verified
   this one is NOT a bug: the model artifact lives outside
   `apps/api`'s Docker build context, so that mount is how the artifact
   reaches the container in every environment, not a dev convenience.

7. **Connection-test endpoint asserted `"passed": true` for
   `database_write_reachable` and `ingestion_pipeline_reachable` without
   ever attempting either.** Verified by reading the original code — the
   comment claimed "this request itself proves it," which proves a
   connection exists, not that a write succeeds (a read-replica
   connection string or a role with SELECT-only would have passed the
   old check and then failed on every real device). Fixed to genuinely
   perform both: an actual `AuditLog` INSERT inside a SAVEPOINT that is
   always rolled back (verified empirically to leave zero residue via a
   dedicated test querying the table before/after), and an actual call
   into `services/hardware_service.py`'s real normalization function.

**🟡 Confirmed real, judged worth fixing (review called these nice-to-have, not blocking):**

8. **Sensor fault recovery cleared `is_faulted` after a single clean
   reading**, so an intermittently-faulty sensor (e.g. a loose wire) would
   flap healthy/faulted on every alternating reading. Fixed: a new
   `Sensor.consecutive_clean_readings` counter (migration added) requires
   `FAULT_RECOVERY_THRESHOLD = 3` consecutive clean readings before
   clearing a fault; any single bad reading resets the counter to zero.
   Verified with two tests: one confirming recovery takes exactly 3 clean
   readings in a row (not 1, not 2), one confirming a sensor alternating
   bad/good/bad/good never accumulates enough of a streak to recover and
   stays flagged throughout.

**Checked and found FALSE — not fixed, because there was nothing to fix:**

9. The review claimed `GET /health/full`'s direct `db: AsyncSession =
   Depends(get_db)` dependency could fail before the endpoint's own
   try/except blocks ever ran, if PostgreSQL were down. This is **not
   true** for this codebase: `AsyncSessionLocal()` does not eagerly open
   a connection — SQLAlchemy's async engine connects lazily, on first
   actual query. Verified directly: pointed `DATABASE_URL` at a
   deliberately unreachable host/port and called the live endpoint
   through the real FastAPI app — it returned `200` with
   `"status": "degraded"` and `"database": {"status": "down", ...}`
   exactly as designed, not a crash. Repeating an unverified claim back
   as a fix would have been dishonest busywork; this is stated here
   instead so the false claim isn't silently re-raised in a future review.

**Verification method for this round, stated precisely, same discipline
as Section 0:** PostgreSQL and Redis were running live in this build
environment (not freshly reinstalled for every fix — reused across the
session, which caused one confusing but harmless artifact: running
`pytest` twice against the same database without resetting it in between
produced spurious duplicate-key errors from the session-scoped admin-user
seed fixture trying to re-seed a non-empty `users` table — not a code bug,
diagnosed and confirmed by resetting the database and re-running once
cleanly). All 5 Alembic migrations (2 carried from V8, 3 new: consumption
hardware fields, sensor fault-recovery counter) applied cleanly in
sequence against a fresh database. The full test suite — now **79
tests** (73 carried over from V8 — 49 from V7 + 24 from V8 — plus 4 for
consumption-routing/heartbeat/race-safety,
plus 2 replacing the old single-reading fault-clear test with proper
multi-reading recovery coverage, plus 1 for the connection-test write
probe) — passed completely, twice, on two separate clean runs. nginx
routing was verified with genuinely live traffic through a real nginx
process, not configuration inspection alone — stronger verification than
either V7 or the original V8 had for this component. The frontend was
re-type-checked (`tsc --noEmit`) and rebuilt for real (`next build`,
all 11 routes) after the `lib/api.ts` fix. One self-inflicted bug during
this very process is also disclosed here rather than silently corrected
out of the historical record: an early attempt at a one-line pydantic
config fix used a `str_replace` whose matched text was insufficiently
specific and deleted an adjacent class declaration (`AlertOut`) as a side
effect; caught immediately by the same "recompile and re-run tests after
every change" discipline this whole section describes, not by luck.

## 0b. Hardware Emulator — Real HTTP End-to-End Verification, and Sensor Onboarding

Everything in Sections 0/0a describes the hardware/IoT integration layer
verified through `pytest`'s in-process ASGI transport — real code, real
database, but never over an actual network socket. This round closes that
specific gap: `tools/hardware_emulator/` is a standalone software emulator
that speaks the real `/api/v1` wire protocol against a genuinely running
`uvicorn` server, over real HTTP, and it was actually run — not just
written. Full detail, including a real bug this run caught and a real
finding about the NRW/AI engine's assumptions, is in
`tools/hardware_emulator/README.md`; this section summarizes it.

**New: `POST /zones/{zone_id}/sensors`** — admin-only sensor onboarding.
Found and closed as a real gap identified during external review: there
was no way to register a new physical sensor through the API at all, only
through seed scripts or the internal CSV/simulator services. This is the
missing piece of the full commissioning workflow (register zone -> register
sensor -> register device -> test connection -> send readings) earlier
review documents described as the ideal target flow. Covered by 4 new
tests in `tests/test_devices.py`.

**A real test-isolation bug, found and fixed the same day it was
introduced:** the first version of the sensor-onboarding tests added
extra sensors directly into the shared, session-scoped seeded test zone.
Sensors are deliberately NOT cleaned between tests (the seeded zone's own
sensors need to persist for the whole test session) — so those extra
sensors silently broke every other test's "exactly one active FLOW_INLET
sensor per zone" assumption, causing `sqlalchemy.exc.MultipleResultsFound`
in unrelated test files (`test_maintenance.py`, `test_simulator_ai_alerts.py`,
`test_worker.py`) the moment they ran after the new tests in file order.
Caught immediately by running the full suite on a genuinely fresh
database — not assumed safe because the new tests passed in isolation.
Fixed with a new `fresh_zone_id` pytest fixture giving sensor-onboarding
tests their own isolated, auto-cleaned-up zone instead of polluting the
shared one.

**The hardware emulator itself** (`provision_demo_gateway.py` +
`gateway_emulator.py`) was run for real against a live server and
confirmed, live: the full commissioning workflow over real HTTP; unit-
variety normalization (rotating `L/min`/`L/s`/`m3/h`, `bar`/`kPa`/`psi`,
`L`/`m3` per cycle) converting correctly over the wire; a simulated
uplink outage buffering 6 readings locally and flushing them in one real
batch on reconnect; a deliberately-injected out-of-range reading being
rejected and immediately reflected as `is_faulted: true` with the exact
expected reason via a live `GET`; and — genuinely, not staged — real-time
offline detection, where letting actual wall-clock time pass past the
180-second threshold between two separate verification steps caused
`is_online` to flip to `false` on its own.

**A real bug in the emulator itself, caught only by running it for
real:** its first version needed the mathematical *inverse* of the
server's raw-unit-to-canonical conversion, but reused the same forward
formula instead of inverting it — silently generating physically absurd
values whenever `m3/h` or `psi` was randomly chosen as the reported unit.
A unit test calling the conversion function directly would not have
caught this as clearly as reading the real rejection reason in a live
server's actual response did. Fixed and re-verified live.

**A real, disclosed boundary, not smoothed over:** running
`POST /nrw/calculate` and `POST /ai/predict/{id}` against the emulator's
actual ingested data produced a negative NRW% (correctly flagged
`data_quality_flag: true` by the engine) and a refused AI prediction
(correctly, since a live demo run has no data in the AI's required
02:00–04:00 night window). Both are the engine behaving exactly as
designed — refusing to fabricate a result from insufficient or
inappropriate data, the same principle Section 9's data-quality flagging
and Section 10's honest AI evaluation already apply elsewhere. The root
cause is entirely on the emulator side: a few real seconds of data spread
across a naive time window, and no realistic way for a live demo to span
an actual night window. The conclusion drawn is stated plainly rather
than reshaped into a cleaner-looking result: this emulator conclusively
proves the ingestion contract (auth, normalization, idempotency, fault
detection, outage handling) works over real HTTP; the existing
`POST /data-sources/demo/{zone_id}` endpoint, which generates a proper
historical backfill spanning real night windows, remains the correct
tool for demonstrating the NRW/AI pipeline specifically.

**Verification method, stated precisely:** a real `uvicorn` process was
started and run against real PostgreSQL/Redis instances in this build
environment (not Docker — still unavailable here, as in every prior
round); `scripts/seed.py` was run for real; `provision_demo_gateway.py`
and `gateway_emulator.py` were both run for real, more than once (the
first run surfaced the unit-conversion bug above; the corrected version
was re-run and confirmed only the deliberately-injected fault was
rejected); device/sensor/health state was queried live via `curl` after
each step, not inferred from logs alone. The full pytest suite — now
**83 tests** (79 from V8.1 plus 4 for sensor onboarding) — was run
against a freshly reset database immediately after these changes and
passed completely on a single clean run.

## 0c. Production Hardening Round — Real Fixes, Real Scans, Real Numbers

This round responded to an external review's explicit "harden before
calling this production-oriented" list. Each item below was independently
checked against the actual code before being called fixed, exactly like
every other round in this document — including one review claim (the zip
containing `.pytest_cache`) that turned out to be true and was a genuine
packaging bug, not a false alarm this time.

**Confirmed real and fixed:**

- **`.pytest_cache/` was leaking into every prior submission zip.**
  Verified by inspecting the actual previous zip's file listing, not
  assumed. `.gitignore` already excluded it, but the zip-creation command
  never did. Fixed.
- **`GET /health/full` was publicly reachable with no authentication**,
  exposing raw exception strings from failed dependency checks and the
  AI model artifact's filesystem path. Fixed: now requires a valid
  session (any role) — confirmed the dashboard's System Health page
  already sends a bearer token, so nothing that was working broke.
  `/health` and `/health/db` deliberately remain unauthenticated
  (container-orchestration liveness/readiness probes cannot supply a
  JWT, and neither leaks anything beyond a bare status). 4 new tests
  (`tests/test_health.py`).
- **No automated test existed for the production SECRET_KEY safety
  check**, despite the README describing it as "verified for all three
  cases" — that verification was a one-off manual check from an earlier
  session, not a permanent test. A parallel, previously entirely-missing
  check was added and tested at the same time: the app now also refuses
  to start with `ENVIRONMENT=production` and the default
  `smartnrw/smartnrw` database credential — the exact same class of risk
  as the SECRET_KEY placeholder, since that default is committed to this
  public repository too. 4 new tests (`tests/test_config.py`), covering
  both checks and both the failing and passing cases for each.
- **Two real, exploitable dependency vulnerabilities fixed, not just
  logged.** `pip-audit` against the pinned `requirements.txt` found 23
  known vulnerabilities across 5 packages. `python-jose` (3.3.0→3.4.0)
  and `python-multipart` (0.0.12→0.0.32) were fully resolved — each bump
  tested by actually re-running the complete test suite afterward,
  including the CSV-import tests that genuinely exercise
  `python-multipart`'s form-parsing code, not assumed compatible.
  `starlette`'s known vulnerabilities were investigated and left
  unfixed for a stated, verified reason: `fastapi==0.115.0` requires
  `starlette<0.39.0`, so a real fix needs a major FastAPI version
  upgrade with full regression testing this round's scope didn't safely
  allow. `pytest` was deliberately left unbumped — an earlier round
  already found that upgrading it breaks this project's session-scoped
  event-loop fixture pattern (Section 0a), and its vulnerability is a
  local dev-time-only concern, not a runtime attack surface. `ecdsa` has
  no upstream fix available and is a transitive dependency this app
  never directly exercises (HS256 JWTs only, no ECDSA operations).
  `npm audit` on the frontend: **0 vulnerabilities**, confirmed clean.
- **`next lint` (`npm run lint`) failed outright under Next.js 16** —
  confirmed by actually running it (`Invalid project directory provided,
  no such directory: .../lint`), not assumed from the version number
  alone. The first fix attempt (the commonly-documented
  `eslint-config-next` + `@eslint/eslintrc` FlatCompat bridge) **also
  failed** — also confirmed by running it, a circular-JSON error traced
  to `eslint-config-next` bundling its own nested, conflicting copy of
  `eslint-plugin-react`. Fixed properly by bypassing that bridge
  entirely: `@next/eslint-plugin-next` ships its own native flat-config
  export with no legacy compatibility layer involved. That surfaced a
  second real issue — the newest `eslint-plugin-react-hooks`'s full
  "recommended" preset bundles React-Compiler-era rules (tuned for React
  19) that flagged this project's existing, working, already-tested
  React 18 data-fetching patterns as errors; fixed by using only the two
  rules actually relevant to this stack (`rules-of-hooks`,
  `exhaustive-deps`). The resulting, now-genuinely-working lint run
  found 3 real (if minor) issues in existing code — two unused `catch`
  bindings, one avoidable `any` type — all three fixed. `npm run lint`
  now passes clean: 0 errors, 0 warnings.
- **ESP32 firmware hardened** (still uncompiled/unflashed — seehardware/README.md,
  nothing about that status changed): added real HTTPS support with an
  honestly-documented certificate-verification tradeoff (no real domain
  or CA cert exists for this project yet, matching the same gap
  README.md Section 17 already discloses for nginx itself), reboot-safe
  reading-ID generation via ESP32 NVS with a reserved-block scheme
  (fixing a real data-loss bug: the previous RAM-only sequence counter
  could generate a post-reboot ID identical to a pre-reboot one, and the
  backend's idempotency constraint would then silently treat a genuinely
  new reading as a duplicate replay and drop it), and an optional
  consumption-sensor path closing the gap where the firmware measured
  flow + pressure but never the third quantity NRW's formula needs.
  `hardware/README.md` — referenced by both the firmware and the BOM
  document but never created — now exists.
- **Real, honest load testing performed**, not claimed. A real `uvicorn`
  process, actually run against real PostgreSQL/Redis in this build
  environment, was hit with genuine concurrent HTTP traffic
  (`tools/load_test/`) at three concurrency levels on both a trivial
  liveness endpoint and a real database-backed authenticated endpoint.
  Real numbers are reported (e.g. ~620 req/s at 50 concurrent clients on
  `/health`; visible latency growth under concurrency on the DB-backed
  endpoint, as expected from a single uvicorn worker), explicitly scoped
  as characterizing this specific single-worker sandbox VM — not a claim
  of production-scale capacity, and not extrapolated beyond what was
  actually measured.
- **A complete, platform-by-platform install/run guide** (`INSTALL.md`)
  was written covering Docker Compose and direct (non-Docker) setup on
  Windows, macOS, and Linux, including the hardware emulator and test
  suite. Its Linux command sequences are the literal commands actually
  run throughout this project's verification history; its Windows/macOS
  translations follow those tools' own documented platform conventions
  but — stated in the guide itself, not hidden — have not been
  independently run on a physical Windows or macOS machine.

**Verification method, stated precisely:** the complete test suite —
now **91 tests** (83 from the previous round plus 4 for `/health/full`
authentication plus 4 for the production database-credential check) —
was run against a freshly reset PostgreSQL/Redis instance after every
individual change in this round (the health-endpoint fix, each dependency
bump, the lint fix), not once at the end — the same discipline as every
prior round, applied more times in a row than usual because more
individually risky changes were made. The frontend was re-verified with
`tsc --noEmit`, the new working `npm run lint`, and a real `next build`
producing all 11 routes, after the lint-tooling fix specifically, since
that fix touched files across the whole `apps/web` tree.

## 0d. Firmware Unit/Config Fixes and a Real Full-Chain Integration Test Suite

An external review of the previous archive found two genuine, verifiable
bugs in the ESP32 firmware, and separately, this round closed a real gap
neither the hardware emulator nor any existing test could close on its
own: proving the complete chain — device-authenticated hardware ingestion
through NRW calculation, AI anomaly detection, automatic alerting, and
maintenance resolution — actually works together, not just as
independently-tested pieces.

**Firmware bugs, confirmed real and fixed:**

- **Consumption sensor sent the wrong physical quantity.** The optional
  consumption path sent a flow RATE (`unit: "L/min"`) for a
  `CONSUMER_METER` sensor, but the backend's accepted-unit table for that
  sensor type (`services/hardware_service.py`'s `_VOLUME_TO_L`) only
  recognizes `"L"` and `"m3"` — a volume, not a rate. Verified by reading
  that table directly: `"L/min"` isn't in it at all, so every consumption
  reading from this path would have been rejected outright with
  "unrecognized unit," not silently misinterpreted. Fixed by integrating
  the pulse-frequency measurement into an actual volume (rate × elapsed
  time) before sending it, matching what `ConsumptionReading.volume_liters`
  and the NRW engine's billed-consumption term actually expect.
- **Default configuration didn't work out of the box.** `USE_TLS`
  defaulted to `true` while `API_PORT` defaulted to `8000` — the port
  FastAPI's plain-HTTP dev server listens on, not an HTTPS endpoint. The
  out-of-the-box default would have tried to speak TLS to a port that
  isn't serving it and simply fail to connect. Fixed by defaulting
  `USE_TLS` to `false`, matching the one working configuration this
  project's own nginx setup actually supports today (no TLS termination
  in front of it yet — see Section 17); `USE_TLS=true` remains fully
  implemented and documented as the correct choice once that changes.

**A new, previously-missing test file** (`tests/test_full_chain_scenarios.py`)
closes a specific, disclosed gap: the hardware emulator (Section 0b)
proved live, over real HTTP, that ingestion/normalization/idempotency/
fault-detection work — but explicitly could NOT prove the NRW/AI/alert
chain from that same data, since a live demo run has no way to span the
AI's required 02:00-04:00 night-flow window in a few real wall-clock
seconds. A pytest test has no such constraint: it submits a full
realistically-timed day of readings through the SAME real device-
authenticated `/api/v1/readings/batch` endpoint the emulator uses, then
walks the result through real NRW calculation, real AI prediction, real
automatic alert creation, and a real maintenance-response cycle to
resolution — the first place in this project proving that complete chain
end-to-end from the hardware path specifically, not the internal
simulator.

**Building this test surfaced three more real, distinct calibration
bugs, each found only by actually running it and reading a genuine
failure — not by inspecting numbers and assuming they looked
plausible:**

1. An initial "normal" scenario's night-time flow (950 L/min) was
   actually *higher* than its own daytime flow (1100 L/min) — nowhere
   near `ml/training/generate_dataset.py`'s documented realistic
   night-flow ratio of 8-18% of daytime flow. The trained model
   correctly flagged this as anomalous even though the test intended it
   as the normal case.
2. Fixing the night ratio alone wasn't enough: a separately-guessed flat
   consumption constant (900 L per 2-hour reading) was off by roughly
   two orders of magnitude relative to the trapezoidal input volume that
   flow profile actually produces, yielding an enormous implied NRW%
   regardless of how correct the night-time shape was.
3. Fixing that by computing consumption *from* the same trapezoidal
   formula `services/nrw_service.py` itself uses (targeting the training
   data's documented 8-14% normal baseline) immediately surfaced a
   third, distinct problem: at the original flow scale, the resulting
   per-reading consumption volume exceeded the backend's own real
   plausibility bound for `CONSUMER_METER` readings (50,000 L) — the
   live ingestion validation correctly rejected 12 of 36 readings in the
   test's own batch, caught by the test's accepted-count assertion, not
   silently passed. Fixed by scaling the whole flow profile down to a
   smaller, equally realistic zone size.

None of these three were framework bugs — every one was the test's own
input data being physically unrealistic, and every one was caught
because the real backend code (the trained model, the NRW formula, the
ingestion plausibility bounds) behaved correctly and rejected or flagged
unrealistic input exactly as designed.

**Verification method, stated precisely:** the complete test suite — now
**94 tests** (91 from the previous round plus 3 for the full-chain
scenarios) — was run against a freshly reset PostgreSQL/Redis instance
after each of the calibration fixes above, not once at the end, and
passed completely on a final clean run. The firmware fixes were verified
the only way possible in this environment: by reading the exact backend
tables and configuration they need to match (`_VOLUME_TO_L`,
`API_PORT`/`USE_TLS`'s actual working combination), not by compiling —
the ESP32 toolchain was unavailable in that round's environment.
(Update, 2026-09-05: a later round did get a real ESP32 toolchain
working and compiled this firmware for real — see Section 0e.)

## 0e. Independent Re-Verification Round — Dependency Security, Firmware Compile, Frontend/Docker/Emulator Re-Run

This round re-verified as much of the project as this sandbox physically
allows, from a fresh clone, rather than trusting prior sessions' claims.
Full detail in `docs/DEVELOPMENT_HISTORY.md`'s 2026-09-05 entry; summary:

- **`pip-audit` found 17 real CVEs.** Fixed 16 by replacing `python-jose`
  with `PyJWT` (only one file used it) and bumping `fastapi` 0.115.0 →
  0.141.1 (pulls `starlette` 1.6.0). Verified with the full 94-test suite
  passing on a freshly reset database after each change, not assumed.
  Attempted to close the 17th (pytest itself, dev-only) by bumping
  pytest-asyncio to 1.x; that broke 80 of 94 tests via a real event-loop/
  fixture incompatibility, was reverted, and is documented as a
  deliberate trade-off in `tests/conftest.py` rather than forced through.
- **ESP32 firmware compiled for real, for the first time.** Installed
  `arduino-cli` + the ESP32 core + `ArduinoJson` from GitHub release
  assets. First attempt failed on ~15 "not declared" errors — an
  artifact of this sandbox only having generic `ctags` rather than
  Arduino's patched fork for `.ino` auto-prototyping, not a code bug.
  Fixed by adding explicit forward declarations (more portable practice
  regardless). Second attempt compiled clean: 906,701 bytes (69% flash),
  50,056 bytes RAM (15%), real flashable `.bin`/`.elf` output. This
  proves the C++ compiles correctly against the real ESP32 toolchain —
  it does **not** prove the firmware has run on physical hardware; no
  physical ESP32 was available, and that remains unverified.
- **Hardware emulator re-run live**, against a genuinely running
  `uvicorn` process in this session — commissioning, unit normalization,
  outage buffering, fault injection, and offline detection all
  reproduced as documented.
- **Frontend**: `npm install` (0 vulnerabilities), `npm run lint` (clean),
  `npm run build` (TypeScript clean, all 11 routes generated) — all
  previously unverified. Production server started; got real 200s on
  `/login` and `/dashboard/alerts`.
- **Docker**: `docker compose config` validated for both dev and prod
  combinations (removed an obsolete `version:` field). Confirmed the
  prod overlay publishes only port 80. A full `docker compose build`
  failed on a 403 pulling `python:3.12-slim` — this sandbox's network
  allowlist excludes Docker Hub, a sandbox constraint, not a project
  defect. A full build/up run remains something only a normal-internet
  machine can confirm.

## 0f. A Real Bug Found During a Live Demonstration — Regression Test Added

While running a genuine end-to-end demonstration (not a scripted test —
starting the full live stack and walking through login, device
provisioning via the hardware emulator, and the resulting readings
reaching NRW/AI/alerts), the emulator's provisioning flow was run
against a zone that already had its own simulator-managed sensors. That
is a completely legitimate, supported thing to do — a real device can
share a zone with the simulator. But calling `/data-sources/simulate`
on that zone afterward returned a genuine, reproducible HTTP 500, with a
`sqlalchemy.exc.MultipleResultsFound` traceback.

Root cause: `simulate_zone_readings` looked up the zone's FLOW_INLET and
PRESSURE sensors with `.scalar_one_or_none()`, which raises the moment
more than one active sensor of that type exists. The function's own
prior code comment already said every sensor it uses should have
`is_simulated=True` — the query just never actually enforced that
filter, so it broke the instant a real (`is_simulated=False`) sensor
was added alongside the original simulated one. This had never been
caught by any of the 94 tests that existed at the time, because none of
them provisioned a real sensor into a zone the simulator also used —
a genuine coverage gap, not a flaw in the tests that did exist.

Fixed by adding the missing `is_simulated=True` filter to both lookups
(flow_inlet and pressure) and switching from `.scalar_one_or_none()`
(raises on >1 row) to `.scalars().first()` (defensive). Verified live:
reran the identical failing request against the running server, got a
`200 OK`, then completed the full chain on that same zone — NRW
calculated, AI correctly flagged it as a high-severity anomaly, alert
created automatically.

A regression test (`test_simulate_readings_with_a_second_real_sensor_in_zone`,
`tests/test_simulator_ai_alerts.py`) was then added, bringing the total
to 95. Writing it surfaced one more thing worth being honest about
rather than assuming: a related but genuinely different case — two
*simulated* sensors of the same type in one zone, rather than one
simulated and one real — no longer crashes either, but only because
`.scalars().first()` silently picks whichever row an unordered query
happens to return first, which is not a documented guarantee. That
specific case was not the reported bug and was not "fixed" further; the
test verifies and records the actual current behavior instead of
asserting an untested assumption about it.

## 1. Project Overview

SmartNRW computes Non-Revenue Water from sensor data and uses an anomaly-
detection model to flag zones likely to have an active leak, before a
manual audit would catch it. It exists to demonstrate a working, physically
correct answer to PRJ_318's brief — not a mockup.

## 2. PRJ_318 Alignment

| Requirement | Where it's addressed |
|---|---|
| AI | Isolation Forest anomaly detector, evaluated against a naive baseline (Section 10) |
| Cloud Computing | Dockerized multi-service architecture (Section 4) |
| Performance | Async FastAPI backend, indexed time-series queries |
| Automation | A background worker detects zones with unprocessed sensor data and automatically runs NRW calculation, AI scoring, and alert creation (Section 3); still triggered per-cycle rather than event-driven — see Section 15 |
| Security | JWT auth, Argon2id hashing, RBAC, rate limiting, audit logging (Section 12) |
| Scalability | Stateless API containers, externalized DB/cache, environment-driven config |
| Real-world usability | Web dashboard with live NRW trends and AI risk scores |

## 3. Features

- Secure authentication (JWT, subject = user ID not email) with role-based access control (admin, engineer, viewer)
- Water zone and sensor data model
- **Hardware-optional data ingestion** (Section 4a, Section 11a): live simulator, CSV bulk import, and a versioned, device-authenticated REST API (`/api/v1/readings/batch`) that real IoT sensors/gateways can call directly — with server-side unit normalization, timestamp/clock-drift validation, duplicate protection, and automatic sensor fault flagging — the platform doesn't care which source fed it
- Physically correct NRW calculation via trapezoidal flow integration, not naive summation
- Automatic data-quality flagging for physically impossible NRW results
- Isolation Forest anomaly detection, with an honestly reported comparison against a naive threshold rule, and explicit disclosure of which contamination configuration produced the live model
- **Automatic alert creation** on HIGH/CRITICAL AI predictions, with a full OPEN → ACKNOWLEDGED → RESOLVED lifecycle enforced server-side (invalid transitions, e.g. going backwards or acting on a resolved alert, are rejected)
- **Maintenance workflow**, integrated with alerts: a task linked to an open alert acknowledges it; completing the task resolves it — the actual detect → respond → fix → close loop, verified end-to-end
- **Background automation worker** that detects zones with unprocessed sensor readings and automatically runs NRW calculation, AI prediction, and alert creation without an explicit API call per step — verified idempotent (running it twice doesn't reprocess the same window), and writes a Redis heartbeat every cycle so `/health/full` can tell a stuck worker from a running one
- **Device management**: admin-issued, SHA-256-hashed, per-zone device credentials with heartbeat-derived online/offline status and a connection-test endpoint that proves the ingestion path works without physical hardware present
- Sensor-type/unit consistency validation on every ingested reading
- **Aggregate system health check** (`GET /health/full`): database, Redis, background worker, and AI model artifact checked independently, never masking one failure behind another
- Web dashboard: zone overview, NRW history charts, AI risk display, Data Sources (run simulations), Alerts, Maintenance, Sensors, Devices, and System Health — all backed by real API calls, not static mockups
- Persistent audit logging and Redis-backed login rate limiting
- **95 automated pytest tests** (49 from V7, 24 added in V8, 6 added in V8.1, 4 added for sensor onboarding, 8 added in the production-hardening round for health-endpoint auth and startup safety checks, 3 added for full-chain hardware-to-resolution integration scenarios — Section 0d, 1 added as a regression test for a real `MultipleResultsFound` crash found during a live demonstration — see Section 0f) covering auth/RBAC, rate limiting, NRW math, validation, the simulator, AI predictions, the alert/maintenance lifecycle, hardware ingestion, device request throttling, consumption-hardware NRW correctness, sensor onboarding, health-endpoint authentication, production startup safety, complete end-to-end scenarios from device-authenticated ingestion through alert resolution, and the simulator's sensor-lookup behavior when a zone has both simulated and real/hardware-provisioned sensors — run against a dedicated test database, independent of the dev database, and confirmed passing on a clean single run against a live PostgreSQL/Redis instance

## 4. Architecture

```
Internet
   │
   ▼
nginx (production only — see Section 16)
   │
   ├─→ / → Next.js (dashboard)
   │
   └─→ /api/* → FastAPI (auth, NRW engine, AI inference, alerts, maintenance)
                   │
                   ├── PostgreSQL (10 tables: users, zones, sensors, readings, NRW
                   │                records, AI predictions, alerts, maintenance, audit)
                   ├── Redis (login rate limiting)
                   └── Isolation Forest model (loaded from a trained artifact)

Worker (separate container, same codebase as FastAPI)
   │
   └── polls for unprocessed sensor data, runs NRW + AI + alert
       creation automatically — see Section 3 and app/workers/
```

Five core services run via Docker Compose with health-checked startup
ordering (postgres, redis, api, worker, web); the production-style
invocation adds a sixth (nginx). See Section 16 for what
"cloud-ready" does and does not mean here, and for the difference between
the local-dev and production-style Compose invocations.

## 4a. Data Sources — Hardware-Optional by Design

SmartNRW is a software platform, not a hardware project. It never requires
physical sensors to run, demo, or evaluate — but nothing about the design
prevents connecting real ones later. Three ways to get data in, all
producing the exact same validated `WaterReading`/`ConsumptionReading` rows:

1. **Simulator** — `POST /data-sources/simulate/{zone_id}` generates
   realistic flow, pressure, AND consumption readings for a zone's actual
   sensors, live, on request — a complete, self-contained NRW scenario, not
   just flow data with nothing to compare it against. `scenario=leak`
   reproduces the same signal shape (elevated night flow, gradual pressure
   drop) the AI model was trained to recognize, calibrated toward a
   realistic target NRW% rather than an arbitrary one. Consumption is
   calibrated using the exact same trapezoidal integration function the
   NRW engine itself uses (imported directly, not reimplemented), so
   there's no risk of the simulator's math silently diverging from
   production's.
2. **One-click demo** — `POST /data-sources/demo/{zone_id}` chains
   simulate → NRW calculate → AI predict into a single request, for live
   demonstrations. It calls the same service functions the individual
   endpoints use — convenience composition, not a separate code path with
   different behavior. Repeated calls on the SAME zone are safe: each zone
   has its own private, monotonically advancing virtual timeline, so a
   second call continues from where the first left off instead of
   overlapping it — you can run "day 1 normal, day 2 leak, day 3 resolved"
   on one zone as an actual demo narrative. This replaces an earlier,
   worse design that required picking a different zone every time — found
   and fixed by actually chaining calls and hitting the problem, not by
   reasoning about it in the abstract.
   A frontend page at `/dashboard/data-sources` exposes this — pick a
   zone, pick normal or leak, hit run, see the NRW% and AI risk score
   immediately, no curl required.
3. **CSV import** — `POST /data-sources/import-csv` bulk-loads historical
   or externally-sourced readings. Every row goes through the identical
   validation a single live API call would (sensor exists, is active, unit
   matches sensor type, physical range, no future timestamps); bad rows are
   reported individually and skipped, not silently dropped and not allowed
   to abort the rows that are valid.
4. **Real IoT hardware** — this is not a separate code path. Any sensor or
   gateway that can make an authenticated HTTP POST to `/readings/water` or
   `/readings/consumption` already works with this system today. There is
   no additional MQTT/protocol adapter here — building one without a real
   broker or device to test against would mean shipping unverified
   integration code, which this project has deliberately avoided
   throughout.

The correct project statement: *"SmartNRW is a hardware-independent
software platform. It supports simulated and imported data for development,
testing, and demonstration, while its ingestion API is the same interface
real flow and pressure sensors would use if connected."*

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, SQLAlchemy (async) |
| Database | PostgreSQL 16, Alembic migrations |
| Cache / rate limiting | Redis 7 |
| AI/ML | scikit-learn (Isolation Forest), pandas, numpy |
| Deployment | Docker, Docker Compose |

## 6. Installation

**Full platform-by-platform instructions (Windows/macOS/Linux, both with
and without Docker) are in `INSTALL.md`** — added specifically because a
one-liner here isn't enough to actually get this running on a machine
that isn't the one it was built on. What follows is the quick-start
version for Docker on any platform; see `INSTALL.md` for everything else,
including running services directly without Docker, the test suite, the
hardware emulator, and a platform-specific troubleshooting table.

```bash
git clone <this repo>
cd smart-nrw
cp .env.example .env        # macOS/Linux
copy .env.example .env      # Windows
```

Generate a real secret key (do not use the placeholder in production):
```bash
openssl rand -hex 32
# paste the output into .env as SECRET_KEY=
```

```bash
docker compose up --build
```

## 7. Configuration

All configuration is environment-variable driven — see `.env.example` for
the full list. Production secrets are environment-driven; the values
committed in `.env.example` are development fallback defaults (e.g.
`smartnrw`/`smartnrw` for the local Postgres password), not real secrets,
and are documented as such rather than claimed to not exist.

## 8. Database

Ten tables: `users`, `water_zones`, `sensors`, `water_readings`,
`consumption_readings`, `nrw_records`, `ai_predictions`, `alerts`,
`maintenance_records`, `audit_logs`. Managed via Alembic migrations —
apply and seed with:

```bash
docker-compose exec api alembic upgrade head
docker-compose exec api bash -c "PYTHONPATH=. python scripts/seed.py"
```

This creates 1 admin user, 3 water zones, and 9 sensors (3 per zone: inlet
flow, outlet flow, pressure). Verify it worked directly rather than trusting
stdout:
```bash
docker-compose exec postgres psql -U smartnrw -d smartnrw -c '\dt'
docker-compose exec postgres psql -U smartnrw -d smartnrw -c 'SELECT code FROM water_zones;'
```

Every seeded sensor has `is_simulated=True`. This field exists specifically
so the system never presents synthetic data as real sensor data.

## 9. NRW Calculation

Sensor flow readings are instantaneous flow-rate samples (L/min at a
timestamp), not volume totals — summing them directly produces a number
with no valid physical unit. Volume is computed as the time-integral of
flow rate via the trapezoidal rule:

```
volume_segment = ((flow1 + flow2) / 2) x minutes_between(t1, t2)
NRW volume     = Input Volume - Billed Consumption
NRW %          = NRW Volume / Input Volume x 100
```

Verified against hand-calculated values and, end-to-end, against a real
running database: 19,500 L input, 4,500 L NRW, 23.08% NRW on a controlled
test case, matching manual calculation exactly.

A negative NRW result (billed consumption exceeding measured input) is not
physically possible for a correctly functioning system and almost always
indicates a data problem. Such results are stored as-is (never silently
altered) but automatically flagged via `data_quality_flag` rather than
presented as a normal result.

## 10. AI Methodology and Results

Isolation Forest, trained without leak labels as a training target
(ground-truth labels are never passed to `.fit()`) on a 60-zone, 180-day
synthetic dataset with gradual-onset leak injection. This needs one
precise caveat, not a blanket "unsupervised" claim: the default deployment
configuration (`--deploy-mode informed`) sets the contamination
hyperparameter FROM the training set's label distribution — labels are
used to configure the model, just never as something it's trained to
predict. Section 10 below reports what happens without that information
too. Evaluated on 18 zones held out entirely from training (zone-level
split, not row-level, to prevent leakage across time periods of the same
zone).

**Two configurations are reported, because the result depends materially on
one hyperparameter:**

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Contamination informed by training-set label rate (8.68%) | 0.9238 | 0.9238 | **0.9238** |
| Contamination fixed a priori (5%), no label access | 0.9922 | 0.5695 | **0.7236** |
| Naive threshold rule (NRW% > 15) | 0.6677 | 0.9910 | **0.7978** |

**The honest finding:** with contamination informed by actual label
distribution, the model beats the naive rule clearly. With contamination
set the way a real first deployment would have to — without ever
inspecting ground truth — the model *underperforms* the naive rule. This is
reported in full, not smoothed into a cleaner story, because it identifies
a real, named requirement for deployment: an anomaly-rate estimation method
(a small labeled validation period, historical incident data, or domain
expert input) is necessary for the model to deliver its demonstrated
advantage. Full numbers: `ml/evaluation/evaluation_report.json`.

Build the model (required once, outside the API container, before
`/ai/predict` works):
```bash
pip install -r apps/api/requirements.txt
python ml/training/generate_dataset.py
python ml/training/train_model.py --deploy-mode informed
```

**Which model is actually live matters, so it's never hidden:** the
`--deploy-mode` flag controls which of the two configurations above gets
saved to `ml/models/anomaly_model.joblib` and served by the running API.
Default is `informed` (best demonstrated performance — F1 0.9238). Run with
`--deploy-mode independent` to instead deploy the more conservative,
cold-start-realistic model (F1 0.7236 — lower recall, almost no false
positives). Every `/ai/predict` response includes `contamination_mode` in
its `reasons` field, so which configuration produced any given prediction
is never ambiguous, even after the fact.

**Explicit recommendation, not left to the reader to infer:** `informed` is
correct for this repository's purpose — evaluation, demonstration, and
academic submission, where showing the model's best demonstrated
capability is the point. It is NOT what a genuine first production
deployment with no historical incident data should use; that deployment
should start with `--deploy-mode independent` (or a contamination value
derived from a short labeled validation period once real data exists) and
only move to something resembling `informed` after accumulating enough
real, labeled incidents to estimate an actual anomaly rate — using the
training set's synthetic label rate for a real deployment would be
meaningless, since a real utility's true leak rate is unknown a priori,
which is the entire reason this distinction exists in the first place.

## 11. API

Interactive docs at `http://localhost:8000/docs` once running. Key
endpoints: `POST /auth/login`, `GET /zones`, `GET /zones/{zone_id}/sensors`,
`POST /readings/water`, `POST /readings/consumption`,
`POST /nrw/calculate`, `GET /nrw/{zone_id}`,
`POST /ai/predict/{nrw_record_id}`, `GET /ai/predictions/{zone_id}`,
`POST /data-sources/simulate/{zone_id}`, `POST /data-sources/demo/{zone_id}`,
`POST /data-sources/import-csv`, `GET /alerts/{zone_id}`,
`POST /alerts/{alert_id}/transition`, `POST /maintenance`,
`GET /maintenance/{zone_id}`, `POST /maintenance/{task_id}/transition`,
`POST /worker/run-once`, `GET /health/full`.

## 11a. Hardware / IoT Integration API

Added in V8 (see Section 0). Deliberately versioned under `/api/v1/`,
unlike the rest of the API above — firmware in the field is far more
expensive to update than a web frontend, so this is the one surface
where a breaking v2 later, without breaking already-deployed devices, was
worth the extra path segment from day one.

Two separate authentication schemes exist side by side and are never
interchangeable: user endpoints (everything in Section 11) take a JWT
`Authorization: Bearer` header from `/auth/login`; hardware endpoints
below take an `X-Device-Key` header issued once at registration. A user
JWT does not work against `/api/v1/readings/batch`, and a device key does
not work against any user endpoint — confirmed by
`test_ingest_requires_device_auth_not_user_jwt` in `tests/test_devices.py`.

- `POST /api/v1/devices/register` (admin only) — registers a device for
  one zone, returns the plaintext API key **exactly once**. SmartNRW
  itself only ever stores its SHA-256 hash.
- `GET /api/v1/devices`, `GET /api/v1/devices/{device_id}` — list/inspect
  devices, with a computed `is_online` derived from
  `last_heartbeat_at` vs. `DEVICE_OFFLINE_THRESHOLD_SECONDS` (180s), not
  a stored flag a background job has to keep updating.
- `POST /api/v1/devices/{device_id}/revoke` (admin only) — immediately
  invalidates that device's credential; every other device and every user
  account is unaffected.
- `POST /api/v1/devices/heartbeat` (device auth) — "I'm alive." No
  sensor data does not automatically mean zero water usage; it may mean a
  broken gateway, which is exactly what a missing heartbeat surfaces. A
  successful call to `/api/v1/readings/batch` also refreshes the same
  `last_heartbeat_at` (added in V8.1 — a device that only ever ingests
  and never calls this endpoint separately no longer shows incorrectly
  offline; see Section 0a).
- `POST /api/v1/devices/{device_id}/test-connection` (admin/engineer) —
  runs the same checks a real reading would need to pass: device
  recognized, credential active, zone exists, heartbeat recent, and (V8.1
  — previously these two asserted `true` without testing anything, a real
  accuracy gap an external review caught, see Section 0a) a genuine
  database write inside a savepoint that's always rolled back, and a real
  call into the ingestion pipeline's normalization logic — all without
  requiring physical hardware to be present, useful for a live demo.
- `POST /api/v1/readings/batch` (device auth) — accepts up to 500
  readings per request in the device's own reported unit (e.g. `L/s`,
  `m3/h`, `kPa`, `psi`), normalizes server-side to the same internal unit
  the manual-entry path and NRW engine use, validates and UTC-normalizes
  the device's own timestamp with a small clock-drift tolerance, rejects
  a sensor outside the device's authorized zone, and is idempotent per
  device via a caller-supplied `client_reading_id` — a retried batch after
  a network timeout is a safe no-op, not a duplicate, and is now
  concurrency-safe against two simultaneous identical requests (V8.1,
  Section 0a). A reading for a `CONSUMER_METER`-type sensor is routed to
  `ConsumptionReading` (what the NRW engine's billed-consumption term
  actually reads); every other sensor type goes to `WaterReading` — fixed
  in V8.1 after the original version stored everything in `WaterReading`
  regardless of sensor type, making hardware-submitted consumption
  readings silently invisible to NRW calculation (Section 0a). A batch
  with some valid and some invalid readings stores the valid ones and
  reports the rest individually rather than failing the whole request
  (same partial-success approach as CSV import). Fully covered by
  `tests/test_devices.py` (30 tests) — unit conversion correctness,
  out-of-range rejection after normalization (not just on the raw value),
  future-timestamp rejection with drift tolerance, duplicate/idempotency
  behavior including a genuine concurrency race (Section 0a), zone-scoping,
  inactive-sensor rejection, consumption-hardware routing verified against
  actual NRW calculation output, device heartbeat-on-ingestion, and
  multi-reading sensor fault recovery (3 consecutive clean readings
  required, not 1 — see Section 0a and Section 15).

## 12. Security

Implemented and verified, not just claimed:
- Argon2id password hashing
- JWT authentication (30-minute expiry), subject is the user's ID rather
  than email (less directly identifying if a token leaks into logs), role-
  based access control across admin/engineer/viewer, verified to correctly
  distinguish 401 (no/invalid token) from 403 (wrong role)
- No open self-registration — accounts are admin-provisioned only
- Login failure responses don't reveal whether an email exists
- Persistent audit log of login attempts and user creation — a persistence
  guarantee, not a cryptographic immutability guarantee; a genuine
  immutability claim would require append-only storage or hash-chaining,
  neither of which is implemented
- Redis-backed login rate limiting (5 failures per email per 5-minute
  window triggers a 5-minute lockout), verified live including that a
  correct password during lockout is still rejected
- Physical-value validation on sensor ingestion (no negative flow/pressure,
  no future-dated readings, and unit must match what the specific sensor
  type actually measures — a pressure sensor cannot submit a reading
  labeled "L/min")
- Inactive/decommissioned sensors reject new readings rather than silently
  accepting them
- Dependency vulnerability scanning via `npm audit` — caught and fixed a
  critical-severity Next.js CVE during development
- Database credentials are environment-variable driven throughout,
  including in `docker-compose.yml` itself — no password is hardcoded in
  any committed file
- The app refuses to start if `ENVIRONMENT=production` and `SECRET_KEY` is
  still the placeholder value — verified for all three cases (dev +
  placeholder starts fine, production + placeholder fails with a clear
  error, production + a real secret starts fine). Running with a
  publicly-known signing key in production would let anyone forge valid
  admin tokens without touching the database; refusing to start is the
  correct response, not a log line easy to miss in deployment noise.
- **V8: device credentials are a fully separate authentication system
  from user JWTs** — `X-Device-Key` header, checked against a SHA-256
  hash (not the algorithm used for user passwords; see `models/device.py`
  for why that's a deliberate, not lazy, choice), never accepted on any
  user endpoint and vice versa. A revoked device's key stops working on
  its very next request, independent of any other device or user
  account. A device can only write readings for sensors in its own
  registered zone — verified by
  `test_ingest_rejects_sensor_outside_device_zone`.

**Known, named limitations — not hidden. Found during an explicit
security review requested for V8, not glossed over:**
- No refresh tokens; expired sessions require full re-login
- JWTs stored in browser localStorage (more XSS-exposed than an httpOnly
  cookie would be)
- PostgreSQL and Redis are published to the host only under the local-dev
  Compose invocation (Section 16); the production-style invocation keeps
  both private by default, not as something you have to remember to
  configure
- **Rate limiting on device-authenticated endpoints — partially fixed
  during this review, gap honestly scoped rather than overstated.**
  `check_device_request_rate` (`core/rate_limit.py`) now throttles
  `/api/v1/devices/heartbeat` and `/api/v1/readings/batch` to 120
  requests per 60 seconds **per presented-key-hash**, checked before the
  database lookup even runs — this stops a single misbehaving device (a
  firmware bug stuck retrying in a tight loop) or an attacker who has one
  known/leaked/revoked key from flooding the endpoint. It does **not**
  stop an attacker who sends a different random garbage key on every
  request — each distinct garbage key gets its own fresh counter that
  never crosses the threshold, since there's no per-IP or global limiter
  underneath it (see the next bullet). Verified live: the 121st request
  in one minute using the same key gets `429` with a `Retry-After`
  header; the 122nd request using a *different* key does not.
- **No IP-based or global rate limiting anywhere**, only the
  per-email limiting on login and the per-key-hash limiting on device
  endpoints just described. A distributed attacker rotating source emails
  or device keys is not slowed down by anything currently in the
  codebase. Already listed as future scope (Section 17) before this
  security review; still accurate and still unresolved.
- **`/api/v1/devices` and `GET /zones/{zone_id}/sensors` are visible to
  any authenticated role, including viewer**, with no per-zone access
  restriction — a viewer account can see every device and sensor across
  every zone, not just ones "assigned" to them. This matches the
  pre-existing V7 security model exactly: `GET /zones` already exposes
  every zone to every authenticated role, and there is no per-user
  zone-scoping anywhere else in the API either. Not a new hole introduced
  in V8 — but also not fixed by V8, and worth being explicit about if a
  reviewer asks "can a viewer see everything," because the honest answer
  is yes, by design, for the whole application, not just the new
  endpoints.

## 13. Dashboard

Next.js dashboard: login, zone overview with latest NRW% and AI risk score
per zone, a zone detail page with an NRW history chart and AI prediction
table, and a Data Sources page (`/dashboard/data-sources`) that runs a full
simulate → NRW calculate → AI predict cycle from a button click — pick a
zone, pick normal or leak, see the result immediately. V8 added five more
pages, all backed by real API calls rather than static mockups: Alerts
(`/dashboard/alerts` — view and transition OPEN/ACKNOWLEDGED/RESOLVED per
zone), Maintenance (`/dashboard/maintenance` — create tasks, optionally
linked to an open alert, and transition PENDING → IN_PROGRESS →
COMPLETED/CANCELLED), Sensors (`/dashboard/sensors` — per-zone sensor
list showing `is_simulated`/`is_faulted` health), Devices
(`/dashboard/devices` — admin device registration with one-time API key
display, online/offline status, connection testing, revocation), and
System Health (`/dashboard/system-health` — auto-refreshing view of
`GET /health/full`). Role-gated actions (creating a device, transitioning
an alert) check `user.role` client-side for UI purposes; the actual
enforcement is server-side via `require_role` on each endpoint, same as
every other write path in this API — the frontend check exists to avoid
showing a control that would just 403, not as the security boundary
itself. Compiles cleanly with zero TypeScript errors across all eleven
routes (verified with both `tsc --noEmit` and a real `next build`, not
type-checking alone — see Section 0); visual/UX correctness required
manual browser verification, since it could not be verified in this
non-graphical development environment — this remains true for the five
new pages as well.

## 14. Testing

95 automated pytest tests (49 carried over from V7, 24 added in V8 —
22 for the hardware/IoT module, 2 for device-endpoint throttling — see
Section 0, 6 added in V8.1 for consumption-hardware routing, device
heartbeat-on-ingestion, idempotency race safety, and multi-reading fault
recovery — see Section 0a, 4 added for sensor onboarding — see
Section 0b, 8 added in the production-hardening round for
health-endpoint authentication and startup safety checks — see
Section 0c, 3 added for full-chain hardware-to-resolution
integration scenarios — see Section 0d, and 1 added as a regression
test for a real crash found live when a zone has both simulated and
real/hardware-provisioned sensors — see Section 0f), run against a dedicated `smartnrw_test` database
(never the dev database), covering auth/RBAC, login rate limiting, NRW
calculation math (verified against hand-calculated values), sensor/unit
validation, the simulator, AI predictions, the alert lifecycle, the
maintenance workflow and its integration with alerts, and the background
worker including idempotency. Run with:
```bash
createdb -U smartnrw smartnrw_test   # once
cd apps/api
DATABASE_URL=postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw_test \
  PYTHONPATH=. python -m alembic upgrade head
PYTHONPATH=. python -m pytest tests/ -v
```
Confirmed reproducible across more than four independent runs during
development.

**Fresh-environment verification, not just repeated runs in the same
environment:** a long development session accumulates installed packages
incrementally, and their versions can silently drift from what
`requirements.txt` actually pins without that drift being visible. The
full suite was rerun in a genuinely fresh, isolated Python virtual
environment built by nothing more than `pip install -r requirements.txt`
against an otherwise empty environment — the same starting point a new
developer would have. That run surfaced two real bugs the long-running
development environment had been silently hiding:
- `HTTP_422_UNPROCESSABLE_CONTENT` does not exist in the starlette
  version `fastapi==0.115.0` (as pinned) actually depends on — only in a
  materially newer version the long-running environment had drifted to.
  Every route using it would have raised an `AttributeError` on a
  genuinely clean install, turning validation-rejection responses into
  500s instead of 422s. Fixed across six route files.
  (2026-09-05 update: `fastapi` was later upgraded to 0.141.1 for
  unrelated security reasons — Section 0e — pulling in starlette 1.6.0,
  which has the opposite naming: `HTTP_422_UNPROCESSABLE_ENTITY` still
  exists but is now the deprecated alias, and `_CONTENT` is current. The
  six route files were switched back to `_CONTENT` at that point,
  verified by the full suite passing with zero deprecation warnings on
  it afterward. Not a contradiction — just two different pinned
  starlette versions wanting opposite names; whichever constant is used
  must match whatever `requirements.txt` actually resolves to at build
  time.)
- The deployed AI model artifact had been trained with a newer
  scikit-learn than `requirements.txt` pins, triggering scikit-learn's
  own `InconsistentVersionWarning` that this "might lead to breaking code
  or invalid results." Retrained from scratch inside the fresh,
  correctly-pinned environment; the resulting metrics matched every prior
  run exactly, confirming the retrain was reproducible and the original
  results weren't an artifact of the version skew — but the risk was real
  and is now eliminated, not merely noted.

After both fixes, the full suite was run twice more in the fresh
environment: 49 passed both times, and the version-mismatch warning was
confirmed gone.

**Real bugs found while building the suite, not before it existed** —
worth recording, same as every other correction in this document:
- The very first test run produced a cascading "Event loop is closed"
  failure across 26 of 38 tests. Cause: the database engine is a
  module-level singleton bound to whatever event loop is active when
  first used, but pytest-asyncio's default gives each test function its
  own loop. Fixed with a session-scoped `event_loop` fixture.
- A session-scoped fixture that seeds structural test data (admin user,
  zone, sensors) then hit a second, subtler version of the same problem:
  connections it opened were bound to a different loop than the one
  later tests ran under, causing a `RuntimeError` on teardown. Fixed by
  seeding on a private throwaway loop and explicitly disposing the
  engine's connection pool before that loop closes, so every connection
  used during actual test execution is created fresh.
- The model-path resolution in the test fixtures used the wrong number of
  `.parents[]` levels (copied from a file at a different nesting depth),
  silently pointing at a nonexistent path. Caught by checking
  `.exists()` directly rather than trusting the copied pattern, before it
  could cause confusing 503s in six unrelated-looking test failures.
- A test asserting that a leak scenario creates an alert was flaky —
  passed sometimes, failed others — because the simulator's unseeded
  randomness occasionally landed the AI's risk score just below the
  HIGH-severity threshold. Fixed by adding an optional `seed` parameter to
  the simulator (real demos never pass it; tests do, for determinism),
  confirmed to produce byte-identical results across independent runs
  before trusting it.
- A duplicate-alert guard checked `prediction.id` for an existing alert —
  but every re-run of a prediction creates a NEW `AIPrediction` row with a
  fresh id, so the check could never actually match anything and would
  have silently spammed duplicate alerts. Caught immediately by the test
  written specifically to catch it (`test_rerunning_prediction_does_not_
  duplicate_alert`), fixed by joining through to the stable `NRWRecord`
  id instead.

**Backup/restore, tested as a real destructive cycle, not described as a
procedure:** the dev database was backed up with `pg_dump -Fc`, actually
dropped (confirmed empty afterward, not assumed), restored with
`pg_restore`, and both row counts and actual content (user email, zone
names/codes) were confirmed to match exactly. The running application was
then booted against the restored database and confirmed to actually
function — login and zone listing both worked — because matching row
counts alone don't prove a restore produces a working system.

Beyond the automated suite, every backend claim in this README was also
verified by direct manual execution against real running services during
development — the automated tests formalize and preserve that
verification, they don't replace the discipline that produced it.

## 15. Known Limitations

- **A real background worker exists; its long-running behavior is not
  verified.** `POST /worker/run-once` (and the standalone loop in
  `app/workers/worker.py` for actual deployment) detects zones with
  unprocessed readings and automatically runs NRW calculation, AI
  prediction, and alert creation — tested for correctness, including
  idempotency across consecutive runs. What is NOT verified, and cannot be
  verified by running code in this development environment: genuine
  multi-hour continuous operation — connection pool behavior under
  sustained load, memory growth, recovery after a container restart. The
  worker is event-cycle automation (poll → process → sleep → repeat), not
  event-driven (reading arrives → immediately processed) — a message
  queue would be the next step for that.
- **Hardware integration is complete on the platform side for flow,
  pressure, AND consumption; no physical sensor has been connected.** V8
  added device registration, per-device credentials, heartbeat/online-
  offline detection, unit normalization, timestamp/clock-drift validation,
  duplicate protection, zone-scoped authorization, and sensor fault
  flagging (Section 0, Section 11a). V8.1 (Section 0a) closed a real gap
  an external review caught: the original endpoint normalized
  `CONSUMER_METER` units correctly but stored every reading as a
  `WaterReading` regardless of sensor type, so a hardware-submitted
  consumption reading never reached the table the NRW engine's billed-
  consumption term actually queries — silently invisible, not an error.
  Fixed and verified by actually running an NRW calculation afterward and
  confirming the hardware-submitted value changed the result, not just
  that the ingestion call returned 201. What genuinely remains untested is
  a real manufacturer's device actually calling it: real-world firmware
  quirks, network conditions, and hardware failure modes beyond what the
  validation logic anticipates. All sensor data demonstrated so far is
  synthetic/simulated, explicitly flagged as such (`Sensor.is_simulated=True`).
  Device-to-sensor authorization remains zone-level, not sensor-level — a
  device can submit readings for any active sensor in its authorized zone
  if it knows the sensor's UUID, not only a pre-assigned subset. Not a
  security hole (the device still can't touch another zone), but a
  hardening step a real multi-tenant deployment would want, not yet built.
- **Alerts, maintenance, sensors, devices, and system health all have a
  complete backend workflow and a dashboard page.** HIGH/CRITICAL AI
  predictions automatically create an `Alert` (`GET /alerts/{zone_id}`,
  `POST /alerts/{alert_id}/transition`, enforced OPEN → ACKNOWLEDGED →
  RESOLVED, now with a `/dashboard/alerts` page). Creating a
  `MaintenanceRecord` linked to an open alert automatically acknowledges
  it; completing that task automatically resolves the alert (now with a
  `/dashboard/maintenance` page that can create and transition tasks, not
  just display them). Verified live end-to-end: a leak scenario creates
  an open alert, creating a linked maintenance task acknowledges it,
  completing the task resolves it. `/dashboard/sensors`,
  `/dashboard/devices`, and `/dashboard/system-health` are new in V8.
- **Frontend is now interactive on most pages, with one exception.** The
  Data Sources page can trigger a full simulate/calculate/predict cycle;
  Alerts/Maintenance/Devices support real state transitions and creation
  from the UI. What remains display-only or API-only: zone/user
  management and CSV upload from the UI.

## 16. Deployment

Two Docker Compose invocations, genuinely different, not the same setup
with different labels:

**Local development** (`docker-compose up --build`) — auto-loads
`docker-compose.override.yml`, which restores host-published ports for
PostgreSQL and Redis (convenient for connecting a host-installed psql or
GUI tool) and runs the frontend via `next dev`.

**Production-style** (`docker-compose -f docker-compose.yml -f
docker-compose.prod.yml up --build`) — does NOT load the override file
(passing explicit `-f` flags suppresses Docker Compose's automatic
override loading), so PostgreSQL and Redis are reachable only from other
containers on the Docker network, never from the host or internet. The
frontend runs a real production build (`Dockerfile.prod`: `npm ci && npm
run build`, then `npm run start`) — verified by actually running that
build and start sequence and confirming a real HTTP 200 with real page
HTML, not just a successful build exit code.

**Why the base file has no `ports:` for postgres/redis at all, rather than
the production file trying to remove them:** Docker Compose's documented
merge behavior for list-valued fields like `ports` is to concatenate
across `-f` files, not replace — an override attempting `ports: []` to
cancel out a base file's port mapping would silently do nothing. The base
file being secure by default, with the dev override *adding* convenience
ports rather than the prod file trying to *remove* them, sidesteps that
footgun entirely rather than relying on compose behavior that would need
verification against whatever Compose version actually runs it.

**Reverse proxy, now genuinely traffic-tested end to end, not just
syntax-checked:** `docker-compose.prod.yml` includes an `nginx` service
(`infrastructure/nginx/nginx.conf`) routing `/` to the frontend, `/api/*`
to the backend with the `/api/` prefix stripped, and — added in V8.1 after
an external review caught a real bug (Section 0a) — a dedicated
`/api/v1/*` block that preserves the full prefix for the hardware/IoT API,
which is registered on the FastAPI side WITH that prefix baked into the
route itself, unlike every other route. V8's original claim here was
"syntax verified, not traffic-tested" — that gap is now closed: `nginx`
was actually installed in this build environment, run as a real live
process in front of two real backend processes (one standing in for the
frontend, one for the API), and sent genuine HTTP requests through it,
confirming the exact upstream path forwarded for three cases —
`/api/v1/readings/batch` (previously broken, now correct), `/api/zones`
(unaffected by the fix), and `/dashboard` (unaffected). This is real
traffic through a real nginx process, not a description of expected
behavior. What still hasn't been tested: nginx routing to the ACTUAL
FastAPI/Next.js containers inside the full Docker Compose stack — this
round tested nginx's routing logic in isolation with stand-in backends,
which is sufficient to prove the routing rules themselves are correct,
but the full container-to-container path (Docker networking, container
DNS resolution by service name) has not been exercised end to end, since
Docker itself remains unavailable in this build environment.

**Backup/restore, genuinely tested, not merely described:** the dev
database was backed up with `pg_dump -Fc`, the database was **actually
dropped** (not simulated — confirmed empty via `\dt` afterward), restored
with `pg_restore`, and both the row counts and the actual data (user
email, zone names/codes) were confirmed to match the pre-drop state
exactly. Then the running application was booted against the restored
database and confirmed to actually function — login and zone listing both
worked — because a restore that matches on row counts but doesn't produce
a working application isn't a real restore.

**What neither Compose invocation provides, stated plainly rather than
implied:** TLS termination (see `infrastructure/nginx/nginx.conf`'s own
comment on what adding it would require — a real domain and certificate,
neither available here), a production secret manager beyond the fail-fast
`SECRET_KEY` check (Section 12), health monitoring or alerting, and an
automated (rather than manually-triggered) backup schedule. "Production
Docker mode" here means a real production build, a private database, and
a single reverse-proxied entry point — a necessary step toward an
internet-facing deployment, not the whole of one. Say "cloud-ready
containerized architecture," not "production-deployed cloud system,"
unless TLS is actually added.

## 17. Future Scope

- A principled contamination-estimation method for the AI model (Section 10
  demonstrates this is not a cosmetic detail — it determines whether the
  model beats a simple heuristic at all)
- Background automation: sensor reading -> automatic NRW calculation ->
  automatic AI prediction (alert generation from HIGH/CRITICAL predictions
  is already automatic — see Section 3 — but nothing yet triggers NRW
  calculation and AI prediction themselves without an explicit API call)
- TLS termination in front of nginx (the reverse proxy itself, private
  DB/Redis, a production Next.js build, and — as of V8.1 — live-traffic-
  tested routing rules for both the general and versioned hardware APIs
  are all done — see Section 16 — but there is still no HTTPS)
- A real physical sensor/gateway has not been connected — per Section 0/0a/11a,
  the platform-side integration layer (auth, normalization, validation,
  idempotency, fault detection, and — as of V8.1 — consumption-reading
  routing verified against actual NRW calculation output) is built and
  tested; what's left is hardware itself, not application code
- Device-to-sensor authorization is zone-level, not sensor-level (Section
  15) — a device can submit readings for any active sensor in its
  authorized zone, not only a pre-assigned subset; not a security hole,
  but a hardening step a real multi-tenant deployment would want
- MQTT/industrial-protocol support (`DeviceProtocol.MQTT` and
  `.INDUSTRIAL` exist as schema-level placeholders — see Section 11a —
  but only HTTPS is actually implemented)
- A model retraining pipeline with a versioned model registry
- IP-based rate limiting alongside the current email-based and device-key-
  based approaches, for defense in depth against a distributed attacker
  rotating credentials rather than reusing one (Section 12)

## 18. Local Demonstration Credentials — Never Use in Production

`admin@smartnrw.internal.example` / `ChangeMe123!` — a seed placeholder,
not a real credential policy. Rotate immediately in any environment beyond
your own local machine. Forcing a password change on first login would be
a reasonable hardening step before any real deployment; it is not
currently implemented.
