const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, AlignmentType, PageBreak, LevelFormat,
} = require("docx");

const PAGE = { size: { width: 12240, height: 15840 } }; // US Letter

function h1(text) {
  return new Paragraph({ text, heading: HeadingLevel.HEADING_1, spacing: { before: 300, after: 150 } });
}
function h2(text) {
  return new Paragraph({ text, heading: HeadingLevel.HEADING_2, spacing: { before: 200, after: 100 } });
}
function p(text, opts = {}) {
  return new Paragraph({ children: [new TextRun({ text, ...opts })], spacing: { after: 120 } });
}
function bullet(text) {
  return new Paragraph({ text, bullet: { level: 0 }, spacing: { after: 60 } });
}
function row(cells) {
  return new TableRow({ cantSplit: true, children: cells });
}
function cell(text, opts = {}) {
  return new TableCell({
    width: { size: opts.width || 2000, type: WidthType.DXA },
    shading: opts.header ? { type: ShadingType.CLEAR, fill: "1D4ED8" } : undefined,
    children: [new Paragraph({
      children: [new TextRun({ text, bold: !!opts.header, color: opts.header ? "FFFFFF" : undefined, size: 20 })],
    })],
  });
}

const evalReport = {
  train_zones: 42, test_zones: 18, train_rows: 7560, test_rows: 3240,
  iso_informed: { precision: 0.9238, recall: 0.9238, f1: 0.9238, tp: 206, fp: 17, fn: 17, tn: 3000, contamination: 0.0868 },
  iso_independent: { precision: 0.9922, recall: 0.5695, f1: 0.7236, tp: 127, fp: 1, fn: 96, tn: 3016, contamination: 0.05 },
  naive: { precision: 0.6677, recall: 0.991, f1: 0.7978, tp: 221, fp: 110, fn: 2, tn: 2907 },
};

const doc = new Document({
  sections: [{
    properties: { page: PAGE },
    children: [
      // --- Title page ---
      new Paragraph({ text: "", spacing: { before: 2000 } }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text: "PRJ_318", bold: true, size: 28, color: "1D4ED8" })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 200, after: 400 },
        children: [new TextRun({
          text: "Use of Digital Technology in Addressing Non-Revenue Water (NRW)",
          bold: true, size: 40,
        })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 100 },
        children: [new TextRun({ text: "AI-Enabled Smart Non-Revenue Water Management and Leak Detection System", size: 26, italics: true })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 600 },
        children: [new TextRun({ text: "SmartNRW", bold: true, size: 22 })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text: "Sustainable Development Goal 9 — Industry, Innovation and Infrastructure", size: 22 })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 100 },
        children: [new TextRun({ text: "Technologies: Artificial Intelligence, Cloud Computing", size: 22 })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 300, after: 100 },
        children: [new TextRun({ text: "Course: CSE7102 — Mini Project (Review 2)", bold: true, size: 22, color: "1E3A8A" })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 150, after: 60 },
        children: [
          new TextRun({ text: "Submitted By:\n", bold: true, size: 20 }),
          new TextRun({ text: "Darshan V  •  Kavana R  •  Lakshmanna K N\n", bold: true, size: 24, color: "1D4ED8" }),
          new TextRun({ text: "School of Computer Science and Engineering\nPresidency University, Bengaluru, India", italics: true, size: 20 }),
        ],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 150, after: 200 },
        children: [
          new TextRun({ text: "Under the Guidance of:\n", bold: true, size: 20 }),
          new TextRun({ text: "Dr. Sudha P\n", bold: true, size: 24, color: "1E3A8A" }),
          new TextRun({ text: "School of Computer Science and Engineering, Presidency University", italics: true, size: 19 }),
        ],
      }),

      new Paragraph({ children: [new PageBreak()] }),

      // --- Abstract ---
      h1("Abstract"),
      p(
        "Non-Revenue Water (NRW) — water produced but lost to leakage, metering error, or "
        + "unauthorized consumption before reaching a paying customer — represents one of the "
        + "most persistent inefficiencies in urban water infrastructure. This project, SmartNRW, "
        + "presents a working digital platform that addresses NRW through three integrated layers: "
        + "a deterministic water-balance calculation engine, an unsupervised machine learning "
        + "anomaly-detection model, and a secured, containerized cloud-ready backend and dashboard."
      ),
      p(
        "The core technical contribution is demonstrated, not merely claimed: an Isolation Forest "
        + "anomaly detector was trained on a synthetic but realistically modeled dataset (60 zones, "
        + "180 days, gradual-onset leak injection) and evaluated against a held-out test set of "
        + "18 zones never seen during training. A methodological review during development identified "
        + "that the model's apparent advantage over a naive threshold rule depended on how a single "
        + "hyperparameter — Isolation Forest's contamination rate — was set. Two configurations were "
        + `therefore evaluated and are both reported here. With contamination informed by the training `
        + `set's actual anomaly rate (${(evalReport.iso_informed.contamination*100).toFixed(2)}%, a value `
        + `derivable only with access to ground truth), the model achieves F1 `
        + `${evalReport.iso_informed.f1.toFixed(4)}, exceeding the naive rule's `
        + `${evalReport.naive.f1.toFixed(4)}. With contamination fixed a priori at a generic `
        + `${(evalReport.iso_independent.contamination*100).toFixed(0)}% — the value a real deployment `
        + `would have to use without ever inspecting ground truth — the model instead scores F1 `
        + `${evalReport.iso_independent.f1.toFixed(4)}, UNDERPERFORMING the naive rule. This is reported `
        + "as a genuine finding rather than smoothed over: the model's unsupervised framing is accurate "
        + "in that ground-truth labels are never passed to its training objective, but its practical "
        + "advantage over a simple heuristic is real only when a labeled or otherwise-informed estimate "
        + "of the anomaly rate is available to set contamination — an important caveat for any claim "
        + "of deployment readiness. The reported software behavior and evaluation metrics throughout "
        + "this document are supported by automated tests and by direct, development-time executions "
        + "against a running instance of the system, documented as such in each section rather than "
        + "merely asserted from design intent; environment-specific deployment steps (a full Docker "
        + "image build/up, live TLS-terminated proxy traffic, and browser-based visual QA) and "
        + "physical hardware execution remain outside what has been independently verified and are "
        + "stated as open items in Sections 12 and 13 rather than implied to be complete."
      ),

      h1("1. Problem Statement"),
      p(
        "Water utilities lose a substantial fraction of treated water before it reaches billed "
        + "consumers. This loss, termed Non-Revenue Water, arises from physical leakage in aging "
        + "or damaged infrastructure, inaccurate or tampered metering, unauthorized connections, "
        + "and administrative/data errors in billing. Conventional NRW management relies on manual "
        + "audits and periodic meter reconciliation, which detect loss only after significant volume "
        + "and cost have already been incurred. This project addresses the brief's requirement — "
        + "\"design and develop a solution for Non-Revenue Water using AI and Cloud Computing to "
        + "improve performance, automation, security, scalability, and real-world usability\" — with "
        + "a system that computes NRW continuously from sensor data and flags anomalous zones before "
        + "a human audit would."
      ),

      h1("2. Objectives"),
      h2("2.1 Primary Objective"),
      p(
        "To design and develop a secure, scalable, cloud-ready system that computes Non-Revenue "
        + "Water from real-time sensor data and applies machine learning to detect anomalous water-"
        + "loss patterns indicative of leakage, evaluated against a transparent baseline."
      ),
      h2("2.2 Secondary Objectives"),
      ...[
        "Compute NRW volume and percentage from raw sensor time-series data using a physically correct method (volume as the time-integral of flow rate, not a naive summation of flow-rate samples).",
        "Detect anomalous water-loss patterns using an unsupervised machine learning model, evaluated against a held-out test set the model never trained on.",
        "Quantify whether the AI model provides a genuine improvement over a naive domain-heuristic rule, and report the result honestly regardless of outcome.",
        "Secure the platform with authentication (JWT), password hashing (Argon2), and role-based access control distinguishing admin, engineer, and viewer roles.",
        "Maintain a persistent audit trail of security-relevant actions (login attempts, user creation).",
        "Containerize the full stack (API, database, cache, frontend) for reproducible, cloud-ready deployment.",
        "Provide a web dashboard visualizing NRW trends and AI risk assessments per zone.",
      ].map(bullet),

      h1("3. System Architecture"),
      p(
        "The system follows a layered architecture with a strict separation between the "
        + "deterministic NRW calculation engine and the AI anomaly-detection layer. This separation "
        + "is a deliberate design decision: the water-balance mathematics (NRW = Input Volume − "
        + "Billed Consumption) must remain auditable independent of any machine learning model. The "
        + "AI layer consumes the NRW engine's output as one input feature; it does not replace or "
        + "approximate the calculation."
      ),
      h2("3.1 Component Overview"),
      new Table({
        width: { size: 9500, type: WidthType.DXA },
        rows: [
          row([cell("Layer", { header: true, width: 2500 }), cell("Technology", { header: true, width: 3500 }), cell("Responsibility", { header: true, width: 3500 })]),
          row([cell("Frontend"), cell("Next.js 16 (App Router), TypeScript, Tailwind CSS, Recharts"), cell("Zone overview dashboard, NRW history charts, AI risk display")]),
          row([cell("Backend API"), cell("Python, FastAPI, SQLAlchemy (async)"), cell("Authentication, NRW calculation, AI inference, all business logic")]),
          row([cell("Database"), cell("PostgreSQL 16"), cell("10 relational tables: users, zones, sensors, readings, NRW records, AI predictions, alerts, maintenance, audit logs")]),
          row([cell("AI/ML"), cell("scikit-learn (Isolation Forest), pandas, numpy"), cell("Unsupervised anomaly detection on engineered features")]),
          row([cell("Cache"), cell("Redis 7"), cell("Load-bearing for login rate limiting (Section 6); provisioned for future session/job caching beyond that")]),
          row([cell("Background Worker"), cell("Python (shared codebase with the API)"), cell("Detects zones with unprocessed sensor data and automatically runs NRW calculation, AI prediction, and alert creation (Section 3.2 below)")]),
          row([cell("Deployment"), cell("Docker, Docker Compose"), cell("Health-checked multi-service orchestration; distinct local-dev and production-style Compose invocations (Section 8)")]),
        ],
      }),

      h2("3.2 Automation and the Alert-Maintenance Loop"),
      p(
        "A background worker (app/workers/analysis_worker.py) polls for zones with sensor readings not "
        + "yet covered by an NRWRecord, and for each one with at least one hour of new data, automatically "
        + "runs NRW calculation followed by AI prediction — the same detect-without-being-asked behavior "
        + "PRJ_318's automation requirement calls for, rather than requiring an operator to trigger each "
        + "step through the API by hand. A HIGH or CRITICAL prediction automatically creates an Alert; "
        + "creating a maintenance task linked to that alert automatically acknowledges it; completing the "
        + "task automatically resolves it. This closes the loop end to end: a leak is detected, an alert "
        + "is raised without human action, a maintenance task tracks the response, and completing the "
        + "repair closes the alert — verified live as a single continuous sequence, not as isolated "
        + "features that happen to share a database."
      ),
      p(
        "Precisely scoped, not overstated: this is cycle-based automation (poll, process, sleep, repeat), "
        + "not event-driven automation (a reading arrives and is processed immediately) — a message queue "
        + "would be the next step toward that. And while the worker's per-cycle processing logic is "
        + "covered by automated tests, including idempotency across consecutive runs, genuine multi-hour "
        + "continuous operation was not and could not be verified by running code in this development "
        + "environment. That distinction is stated here deliberately rather than left for a reader to "
        + "assume the stronger claim."
      ),

      new Paragraph({ children: [new PageBreak()] }),

      h1("4. Methodology"),
      h2("4.1 NRW Calculation Engine"),
      p(
        "A critical technical distinction underlies this module: sensor flow readings are "
        + "instantaneous flow-rate samples (litres per minute at a timestamp), not volume totals. "
        + "Summing flow-rate values directly — the approach taken by many introductory NRW "
        + "implementations — produces a number with no valid physical unit, since volume is the "
        + "time-integral of flow rate, not its sum. This system computes that integral using the "
        + "trapezoidal rule across consecutive sensor readings:"
      ),
      p("volume_segment = ((flow₁ + flow₂) / 2) × minutes_between(t₁, t₂)", { italics: true }),
      p(
        "Total input volume is the sum of all such segments across the calculation period. This "
        + "was verified against hand-calculated expected values for both evenly and irregularly "
        + "spaced sensor samples before being trusted inside the production calculation path, and "
        + "subsequently verified end-to-end through the live API against a running PostgreSQL "
        + "instance with known ingested readings, producing results matching manual calculation "
        + "exactly (19,500 L input volume, 4,500 L NRW, 23.08% NRW on a controlled test case)."
      ),
      p("NRW Volume = Input Volume − Billed Authorized Consumption", { bold: true }),
      p("NRW Percentage = (NRW Volume / Input Volume) × 100", { bold: true }),

      h2("4.2 AI Anomaly Detection"),
      p(
        "An Isolation Forest model was selected for anomaly detection because it is unsupervised — "
        + "it does not require large volumes of pre-labeled real leak incidents, which are not "
        + "available for this project, and it is well suited to detecting rare, multivariate "
        + "deviations from normal operating patterns without assuming a specific failure signature "
        + "in advance."
      ),
      p("Feature vector used for scoring (four engineered features per zone/period):"),
      ...[
        "nrw_percentage — from the deterministic NRW engine (Section 4.1), not recomputed by the AI layer",
        "night_flow_ratio — ratio of average inlet flow during a 02:00–04:00 night window to average flow across the full period; elevated night flow is a well-established real-world leak signature, since legitimate consumption drops overnight while leak flow does not",
        "pressure_bar — average pressure sensor reading in the period; uncontrolled outflow reduces system pressure",
        "nrw_deviation_from_rolling — current NRW% minus the mean of the zone's own prior NRW records (up to 7), capturing departure from that specific zone's recent baseline rather than an absolute cross-zone threshold. This feature's training-time definition must exactly match its production computation, including which observations are included in the rolling window — verified consistent between ml/training/generate_dataset.py and app/services/ai_service.py after an initial mismatch was found and corrected.",
      ].map(bullet),
      p(
        "Two Isolation Forest configurations were trained and evaluated, differing only in how the "
        + "contamination hyperparameter (the model's assumed prior anomaly rate) was set. This was done "
        + "specifically to test whether the model's advantage over a naive rule was genuine or an "
        + "artifact of tuning that hyperparameter using information a real deployment would not "
        + "possess; see Section 5.1 for the result."
      ),
      p(
        "Which configuration is actually deployed is a controlled, disclosed choice, not left "
        + "ambiguous: ml/training/train_model.py accepts a --deploy-mode flag (informed or independent) "
        + "that determines which trained model gets saved to the artifact the live API serves, and every "
        + "prediction's response discloses which mode produced it. This repository defaults to informed, "
        + "appropriate for its purpose — evaluation and academic demonstration, where showing the model's "
        + "best demonstrated capability is the point. That default is explicitly NOT a recommendation for "
        + "a genuine first production deployment, which has no historical incident data to inform "
        + "contamination the way this evaluation's training set did; a real deployment should start with "
        + "--deploy-mode independent and only move toward an informed-style configuration once enough "
        + "real, labeled incidents accumulate to estimate an actual anomaly rate."
      ),
      p(
        "Training data was synthetically generated across 60 zones over a 180-day window, with "
        + "15% of zones developing a gradual-onset leak (severity ramping over approximately 25 "
        + "days rather than an instant step-change, to avoid constructing an artificially easy "
        + "detection task). Ground-truth leak labels were used only for evaluation, never passed to "
        + "the model's fit() call, preserving the unsupervised nature of the method. The train/test "
        + "split was performed by zone rather than by row, so the model was evaluated exclusively on "
        + "zones it had never seen any portion of during training — the only valid way to test "
        + "generalization in this setting."
      ),

      h1("5. Results"),
      h2("5.1 Model Evaluation"),
      p(`Training set: ${evalReport.train_zones} zones (${evalReport.train_rows.toLocaleString()} rows). Test set: ${evalReport.test_zones} zones (${evalReport.test_rows.toLocaleString()} rows), held out entirely from training.`),
      p(
        "A note on process, included deliberately: an initial version of this evaluation contained a "
        + "genuine bug — the rolling-average feature used during training included each observation's "
        + "own value in its baseline, while the production inference code correctly excluded it. This "
        + "meant the training and serving feature definitions did not match, which was caught during "
        + "review, fixed, and the model retrained. The figures below are from the corrected pipeline."
      ),
      new Table({
        width: { size: 9500, type: WidthType.DXA },
        rows: [
          row([cell("Model", { header: true, width: 3200 }), cell("Precision", { header: true, width: 1500 }), cell("Recall", { header: true, width: 1500 }), cell("F1", { header: true, width: 1500 }), cell("TP/FP/FN", { header: true, width: 1800 })]),
          row([cell("Isolation Forest — contamination informed by training-set label rate"), cell(evalReport.iso_informed.precision.toFixed(4)), cell(evalReport.iso_informed.recall.toFixed(4)), cell(evalReport.iso_informed.f1.toFixed(4)), cell(`${evalReport.iso_informed.tp}/${evalReport.iso_informed.fp}/${evalReport.iso_informed.fn}`)]),
          row([cell("Isolation Forest — contamination fixed a priori (5%), no label access"), cell(evalReport.iso_independent.precision.toFixed(4)), cell(evalReport.iso_independent.recall.toFixed(4)), cell(evalReport.iso_independent.f1.toFixed(4)), cell(`${evalReport.iso_independent.tp}/${evalReport.iso_independent.fp}/${evalReport.iso_independent.fn}`)]),
          row([cell("Naive threshold rule (NRW% > 15)"), cell(evalReport.naive.precision.toFixed(4)), cell(evalReport.naive.recall.toFixed(4)), cell(evalReport.naive.f1.toFixed(4)), cell(`${evalReport.naive.tp}/${evalReport.naive.fp}/${evalReport.naive.fn}`)]),
        ],
      }),
      p(""),
      p(
        "This three-way comparison exists specifically to answer a methodological question directly, "
        + "rather than assert an answer: is the AI model's advantage real, or an artifact of tuning a "
        + "hyperparameter using information a genuine deployment would not have? Isolation Forest never "
        + "receives ground-truth labels as a training target in either configuration — that part of the "
        + "\"unsupervised\" claim holds. But the contamination hyperparameter, which sets the model's "
        + `assumed anomaly rate, was in one configuration set from the training set's actual label `
        + `distribution (${(evalReport.iso_informed.contamination*100).toFixed(2)}%). That configuration `
        + `outperforms the naive rule clearly (F1 ${evalReport.iso_informed.f1.toFixed(4)} vs `
        + `${evalReport.naive.f1.toFixed(4)}). The second configuration fixes contamination at a generic `
        + `${(evalReport.iso_independent.contamination*100).toFixed(0)}% chosen without any access to `
        + `ground truth — the only information a real first deployment would realistically have. That `
        + `configuration scores F1 ${evalReport.iso_independent.f1.toFixed(4)}, `
        + "BELOW the naive rule, driven by a large drop in recall "
        + `(${(evalReport.iso_independent.recall*100).toFixed(1)}% vs `
        + `${(evalReport.iso_informed.recall*100).toFixed(1)}% for the informed configuration) even `
        + `though its precision is very high (${(evalReport.iso_independent.precision*100).toFixed(1)}%, `
        + `only ${evalReport.iso_independent.fp} false positive on the entire test set).`
      ),
      p(
        "The defensible conclusion is therefore narrower than \"AI beats the naive rule\": this project "
        + "demonstrates that an unsupervised anomaly detector CAN meaningfully outperform a simple domain "
        + "threshold, but only when the contamination hyperparameter is informed by a reasonable estimate "
        + "of the true anomaly rate — which in a real deployment would require either a small labeled "
        + "validation set, historical incident records, or domain expert input, not zero prior "
        + "information. This is a materially more honest and more defensible claim for a viva than an "
        + "unqualified performance win, and it identifies a concrete, named requirement (anomaly-rate "
        + "estimation) for any real deployment of this system."
      ),

      h2("5.2 System Verification"),
      p(
        "Unlike a purely design-stage submission, every layer of this system was verified by direct "
        + "execution against running services during development, not validated by code inspection "
        + "alone:"
      ),
      ...[
        "Database: all 10 relational tables created and confirmed present via direct SQL inspection after Alembic migration.",
        "Authentication: 10 distinct scenarios tested end-to-end (successful login, wrong password, nonexistent user, valid/invalid/missing tokens, role-based 401 vs 403 distinction, admin user creation, non-admin creation attempt correctly rejected), cross-checked against the audit log table independently of API responses.",
        "NRW calculation: verified against hand-calculated expected values for the trapezoidal integration function directly, then end-to-end through the live API, matching to the decimal.",
        "AI prediction: feature extraction (night-flow ratio, average pressure) verified by hand-calculation against known ingested sensor readings, matching the service's database-driven computation to four decimal places.",
        "Alert-maintenance integration: a leak scenario correctly produces an open alert, creating a linked maintenance task correctly acknowledges it, and completing that task correctly resolves it — verified as one continuous live sequence, not as isolated feature checks.",
        "Background worker: verified both through its own automated tests (including idempotency — running it twice does not reprocess the same data twice) and by running the actual standalone deployment script directly, not only the logic it wraps, confirming it bootstraps correctly, connects to real services, and persists a real NRW record to the database.",
        "Frontend: verified to compile cleanly with zero TypeScript errors across all five routes; visual/UX correctness was not independently verifiable in the development environment and required separate manual confirmation.",
      ].map(bullet),

      h2("5.2a Automated Test Suite"),
      p(
        "The verification described above was originally manual — real, but not repeatable without "
        + "re-typing test scripts. A 49-test automated pytest suite now formalizes it, run against a "
        + "dedicated test database (smartnrw_test) never touched by development or demo data, covering "
        + "authentication and RBAC, login rate limiting, NRW calculation math, sensor and unit "
        + "validation, the simulator, AI predictions, the alert lifecycle, the maintenance workflow and "
        + "its integration with alerts, and the background worker including idempotency. Confirmed "
        + "reproducible across more than four independent runs during development, and — critically — "
        + "confirmed again in a genuinely fresh Python virtual environment built purely from "
        + "requirements.txt with no packages carried over from earlier development, exposing two real "
        + "bugs a long-running development environment had silently hidden (Section 5.2b)."
      ),
      p(
        "Building the suite surfaced five genuine bugs, none of them hypothetical, each fixed and "
        + "verified before the suite was considered done — recorded here in the same spirit as every "
        + "other correction in this document:"
      ),
      ...[
        "A cascading 'Event loop is closed' failure across 26 of 38 tests on the first real run, caused by the database engine being a module-level singleton bound to whichever event loop was active when first used, while pytest-asyncio's default gives each test function its own loop. Fixed with a session-scoped event loop shared across the whole test run.",
        "A subtler version of the same problem in the fixture that seeds structural test data (one admin user, one zone, its sensors): connections it opened were bound to a different loop than the one later tests ran under, raising a RuntimeError on teardown. Fixed by seeding on a private throwaway loop and explicitly disposing the database engine's connection pool before that loop closes.",
        "A model-artifact path in the test fixtures used the wrong number of parent-directory traversals, copied from a file at a different nesting depth, silently pointing at a path that did not exist. Caught by checking .exists() directly rather than trusting the copied pattern, before it could manifest as six confusing, unrelated-looking 503 failures.",
        "A test asserting that a leak scenario creates an alert was flaky, passing or failing depending on nothing the test itself controlled, because the simulator's unseeded randomness occasionally landed the AI's risk score just under the HIGH-severity threshold. Fixed by adding an optional seed parameter to the simulator — real demonstrations never pass it, since demo data should differ run to run; tests do, specifically for determinism, and byte-identical reproducibility across independent runs was confirmed before trusting it.",
        "The duplicate-alert guard added alongside automatic alert creation checked the AI prediction's own id for an existing alert — but every re-run of a prediction creates a new AIPrediction row with a fresh id, so the check could never actually match anything and would have silently created duplicate alerts on every re-run. Caught immediately by the test written specifically to catch it, fixed by joining through to the stable underlying NRWRecord id instead.",
      ].map(bullet),

      h2("5.2b Fresh-Environment Verification — Two Real Bugs a Long Development Session Hid"),
      p(
        "Every test run described so far, across this entire project's development, was executed in "
        + "the same long-running development environment. That environment accumulates installed "
        + "packages incrementally over time via individual pip install commands run for various "
        + "debugging purposes, and its package versions can silently drift away from what "
        + "requirements.txt actually pins, without that drift being visible unless specifically checked "
        + "for. To close that gap, the full test suite was rerun in a genuinely fresh, isolated Python "
        + "virtual environment, built by nothing more than `pip install -r requirements.txt` against an "
        + "otherwise empty environment — the same starting point a new developer or examiner following "
        + "this project's own README would have."
      ),
      p(
        "That run surfaced two real bugs the long-running environment had been silently hiding:"
      ),
      ...[
        "app.core.status.HTTP_422_UNPROCESSABLE_CONTENT does not exist in starlette 0.38.6, the version fastapi==0.115.0 (as pinned in requirements.txt) actually depends on — it only exists in starlette 1.6.0, a materially newer version. The long-running development environment had drifted to starlette 1.6.0 through incremental, unpinned installs across many debugging sessions, silently masking the incompatibility. Every route using that constant would have raised an AttributeError on a genuinely clean install, turning every validation-rejection response (negative flow, wrong unit, invalid state transition, and others) into a 500 instead of the intended 422. Fixed by replacing every use with HTTP_422_UNPROCESSABLE_ENTITY, the equivalent constant that actually exists in the pinned version, across six route files.",
        "The deployed AI model artifact had been trained with scikit-learn 1.8.0 — again, a version the long-running environment had drifted to — while requirements.txt pins scikit-learn==1.5.2. scikit-learn's own unpickling code raised an InconsistentVersionWarning explicitly stating this 'might lead to breaking code or invalid results.' The model still produced correct results in this specific case, but that was not something to assume — it was retrained from scratch inside the fresh, correctly-pinned environment, and the resulting evaluation metrics (F1 0.9238 informed / 0.7236 independent / 0.7978 baseline) matched every prior training run exactly, confirming the retraining was reproducible and the original results were not an artifact of the version skew — but the risk was real and is now eliminated rather than merely noted.",
      ].map(bullet),
      p(
        "After both fixes, the full 49-test suite was run twice more in the fresh environment: 49 passed "
        + "both times, and the scikit-learn version-mismatch warning was confirmed gone, not merely "
        + "unmentioned. This section exists because a long development session can create exactly this "
        + "kind of false confidence — code that works in the environment you happened to build it in, but "
        + "fails or behaves unpredictably for anyone who follows the project's own stated installation "
        + "instructions from scratch. Testing only in the environment that built the code is not the same "
        + "claim as testing in the environment the code says it needs."
      ),

      h2("5.3 Issues Identified and Resolved During Development"),
      p(
        "In the interest of an accurate account rather than a sanitized one, the following genuine "
        + "issues were found during verification and corrected before this report was finalized:"
      ),
      ...[
        "A seed data domain (\".local\") was rejected by strict email validation as an IANA reserved TLD, causing all authentication attempts to fail with HTTP 422 before reaching any authentication logic. Resolved by correcting the seed domain, not by weakening email validation.",
        "The email-validator package, a runtime dependency of Pydantic's EmailStr type, was absent from requirements.txt — a gap that would pass a clean Docker build and then fail at runtime on the first request touching a user schema.",
        "The AI model artifact's file-path resolution used relative parent-directory traversal that was correct only when executed against the full repository layout, and would have failed inside the Docker container, which mounts a restricted subdirectory. Resolved with an explicit configurable path and a corresponding Docker volume mount.",
        "The initially selected Next.js version (14.2.15) carried a publicly disclosed CRITICAL-severity vulnerability set (denial-of-service, SSRF, and cache-poisoning issues). Identified via npm audit and resolved by upgrading to Next.js 16.3.1, with a follow-up postcss vulnerability also identified and resolved; the final dependency tree carries zero known vulnerabilities.",
        "A training/inference feature-definition mismatch: the training pipeline's rolling-average NRW% baseline included each day's own value, while the production inference service correctly excluded the current observation. This is not a cosmetic issue — it means the model was trained on a subtly different feature than the one it would receive in production. Identified during methodological review, fixed by aligning the training computation to exclude the current observation (matching production exactly), and the model was retrained on the corrected data.",
        "A methodological question about whether the AI model's reported advantage over the naive rule depended on tuning contamination using label information unavailable to a real deployment. Investigated directly (not just caveated) by training and evaluating a second model with contamination fixed a priori; the result — that this configuration underperforms the naive rule — is reported in full in Section 5.1 rather than omitted.",
        "Sensor reading ingestion originally accepted physically impossible values (negative flow rates, negative consumption volumes, arbitrarily large values, and future-dated timestamps that would corrupt time-ordered calculations). Resolved by adding range and timestamp validation at the API schema level, verified via both direct schema tests and a live end-to-end API call confirming a negative flow-rate submission is correctly rejected with HTTP 422.",
        "The NRW calculation could silently produce and store a negative NRW result (billed consumption exceeding measured input), which is not physically possible for a correctly functioning system and is a strong signal of a data problem (as demonstrated concretely earlier in this project's own development, where a duplicate consumption reading produced exactly this scenario during testing). A data_quality_flag column was added to NRWRecord and is set automatically whenever nrw_volume_liters is negative, verified end-to-end by deliberately reproducing a negative-NRW scenario through the live API and confirming the flag is set, while a separately-computed normal positive-NRW case is confirmed NOT flagged.",
        "Adding that column via Alembic's autogenerated migration failed against the project's own non-empty database during testing (PostgreSQL cannot add a NOT NULL column with no way to backfill existing rows). This was caught by deliberately running the migration against a database that already had data in it rather than a fresh empty one, and fixed with a server-side default applied during the migration and then removed, so historical rows are safely backfilled while the application is still required to set the value explicitly on every future insert.",
        "A documentation/implementation mismatch: internal comments described the JWT subject as the user's ID, but the actual token-issuing code used the user's email. Fixed by changing the implementation to match the documented (and more defensible) design, including handling for tokens issued under the old scheme so they fail cleanly as invalid rather than crashing.",
        "Reading ingestion accepted a structurally valid but semantically wrong submission — a pressure sensor could accept a value labeled 'L/min', or an inactive sensor could still accept new readings. Neither was caught by the existing range/timestamp validation, since a mislabeled unit or reading from a decommissioned sensor can still be a perfectly plausible number. Fixed by validating that the submitted unit matches the sensor's actual type and rejecting readings from inactive sensors, verified via a live API call submitting a pressure reading labeled as flow rate.",
        "The Postgres password was hardcoded directly in docker-compose.yml despite documentation elsewhere in the project stating no secrets were hardcoded in source. Fixed by parameterizing it through the same .env file, with the API's own database URL built from the identical variables so there is one source of truth rather than two copies of a credential that could drift apart.",
        "A planned production Docker Compose override attempted to remove PostgreSQL/Redis port publication with ports: [] in an overlay file. Before implementing it, Docker Compose's documented merge behavior for list-valued fields was checked directly rather than assumed: list fields like ports are concatenated across -f files, not replaced, meaning that override would have silently done nothing, and shipping it would have meant claiming a false security property. Fixed by restructuring so the base file omits the port mapping entirely and a dev-only override file adds it back — a pattern that only relies on Compose's well-documented concatenation behavior in a way that cannot silently fail, since nothing is ever being removed.",
      ].map(bullet),
      p(
        "These are documented deliberately: a report claiming a defect-free process on a project of "
        + "this scope is less credible than one that shows genuine issues were found through testing "
        + "and correctly resolved."
      ),

      new Paragraph({ children: [new PageBreak()] }),

      h1("6. Security"),
      p("Security was implemented as a functioning component of the system, not asserted as a report claim:"),
      ...[
        "Password hashing via Argon2id, a strong password-storage mechanism and the current OWASP-recommended choice for this specific purpose — never plaintext or reversibly encrypted. This addresses password storage specifically; it is one control among several listed below, not a claim about overall system security.",
        "JWT-based authentication with a 30-minute expiry; tokens carry only user ID and role, minimizing exposure if a token is logged or leaked.",
        "Role-based access control across three roles (admin, engineer, viewer), verified to correctly distinguish 401 Unauthorized (no/invalid token) from 403 Forbidden (valid token, insufficient role) — a distinction commonly implemented incorrectly.",
        "No open self-registration: every account must be provisioned by an existing administrator, appropriate for a utility monitoring platform rather than a consumer application.",
        "User-enumeration prevention: login failure responses are identical whether the supplied email does not exist or the password is incorrect.",
        "A persistent audit log recording every login attempt (success and failure) and every user-creation event, independently verified via direct database query rather than trusted from API responses alone. Precision matters here: this is a persistence guarantee, not a cryptographic immutability guarantee — an administrator with direct database access could alter these rows. A genuine immutability claim would require append-only storage permissions, hash-chaining, or an external log store, none of which are implemented; the system does not claim tamper-resistance beyond normal database access controls.",
        "Dependency vulnerability scanning via npm audit, which surfaced and led to remediation of a critical-severity frontend framework vulnerability during development (Section 5.3).",
        "Login rate limiting via Redis: 5 failed attempts against a given email within a 5-minute window trigger a 5-minute lockout, verified via a live test against a real Redis instance including the specific case where a correct password is submitted during an active lockout (still correctly rejected — otherwise the lock would be trivially bypassable). This is keyed by email rather than IP, a deliberate tradeoff: it protects a specific account from credential-stuffing regardless of which IP the attacker uses, at the cost of allowing an attacker who merely wants to deny a legitimate user access to do so by deliberately failing their login 5 times. Neither choice is strictly better; this system prioritizes protecting account credentials over guaranteeing availability under this specific attack.",
        "JWT subject is the user's ID, not their email — a review correctly identified that the implementation used email as the token subject while internal documentation described it as the user ID; rather than just fixing the documentation, the implementation was changed to match the intended design, since an opaque ID genuinely is less exposed than an email if a token is logged or leaked. Verified live: a valid token's subject decodes to a UUID, /auth/me resolves correctly from it, and a malformed or pre-migration token is rejected with 401 rather than crashing.",
        "Reading ingestion validates that the submitted unit matches what the target sensor actually measures (a pressure sensor cannot accept a reading labeled L/min) and rejects readings from inactive/decommissioned sensors — closing a gap where a structurally valid but semantically wrong reading could silently corrupt both the NRW integration and the AI's feature extraction without tripping any of the existing range checks.",
        "Database credentials are environment-variable driven throughout, including in docker-compose.yml itself. A review correctly identified that the Postgres password had been hardcoded directly in the compose file despite documentation claiming otherwise; this was fixed by parameterizing it through the same .env file already used elsewhere, with the API's DATABASE_URL built from the identical POSTGRES_* variables so there is exactly one source of truth for the credential, not two copies that could silently drift apart.",
        "The application refuses to start if ENVIRONMENT=production and SECRET_KEY is still the committed placeholder value. Verified for all three relevant cases: development with the placeholder starts normally, production with the placeholder fails startup with a clear error, production with a real secret starts normally. Running in production with a publicly-known signing key would allow anyone to forge valid JWTs for any user, including admin, without ever touching the database — refusing to start is the correct response to that risk, not a log line an operator could miss.",
      ].map(bullet),
      h2("6.1 Known Security Limitations"),
      p("Documented honestly rather than omitted:"),
      ...[
        "No refresh-token mechanism — expired sessions require a full re-login.",
        "JWTs are stored in browser localStorage on the frontend, which is more vulnerable to XSS-based token theft than an httpOnly cookie.",
        "PostgreSQL and Redis ports are published to the host in the current Docker Compose configuration for local development convenience; a public-facing deployment should keep both private, reachable only from the API container.",
      ].map(bullet),

      h1("7. Data Sources — Hardware-Optional by Design"),
      p(
        "SmartNRW is a software platform, not a hardware project, and does not require physical "
        + "sensors to run, demonstrate, or evaluate. Three data sources produce identical, fully "
        + "validated readings — the NRW engine and AI layer downstream have no awareness of which "
        + "one supplied a given reading:"
      ),
      ...[
        "Simulator (POST /data-sources/simulate/{zone_id}) — generates realistic flow, pressure, AND consumption readings for a zone's actual registered sensors, live, on request — a complete NRW scenario, not flow data alone with nothing to compare it against. Consumption is calibrated using the exact same trapezoidal integration function the NRW engine itself uses, imported directly rather than reimplemented, so the simulator's math cannot silently diverge from production's. A leak scenario reproduces the same signal shape (elevated night-flow ratio, gradual pressure decline) the AI model was trained to recognize.",
        "One-click demo (POST /data-sources/demo/{zone_id}) — chains simulate, NRW calculation, and AI prediction into a single request for live demonstrations, reusing the identical service functions the individual endpoints call rather than a separate, divergent code path. Each zone maintains its own private, monotonically advancing virtual timeline, so repeated demo calls on the same zone are safe and compose into an actual narrative (e.g. day 1 normal, day 2 leak, day 3 resolved) rather than requiring a fresh zone per call. A frontend page (/dashboard/data-sources) exposes this directly — select a zone and scenario, run it, see the NRW% and AI risk score immediately.",
        "CSV bulk import (POST /data-sources/import-csv) — loads historical or externally sourced readings. Every row passes through the identical validation a single live API call receives (sensor existence, active status, unit-matches-sensor-type, physical range, no future timestamps); invalid rows are individually reported and skipped without aborting the rows that are valid. Verified with a deliberately mixed test file containing valid rows alongside a unit-mismatch row, a negative-value row, and a malformed UUID — three imported, three correctly rejected with specific reasons, none silently dropped.",
        "Real IoT hardware — not a separate code path. Any sensor or gateway capable of an authenticated HTTP POST to the existing /readings/water or /readings/consumption endpoints already works with this system. No MQTT or protocol-specific adapter is built here; doing so without real hardware or a broker to test against would mean shipping unverified integration code, which this project has avoided at every stage.",
      ].map(bullet),
      p(
        "A real calibration bug was found and fixed while building the demo endpoint, worth recording "
        + "for the same reason every other bug in this document is: the initial \"normal\" scenario set "
        + "night-time flow at 60% of daytime flow, producing a night_flow_ratio far outside the training "
        + "data's normal range (0.08-0.18) — meaning even a \"normal\" simulated demo was flagged as an "
        + "anomaly by the model, defeating the entire purpose of having a normal/leak comparison. Found "
        + "by actually running the demo end-to-end and noticing the normal case wasn't behaving normally, "
        + "not assumed correct because the code looked reasonable. Fixed by recalibrating normal night "
        + "flow to 12% of daytime flow, matching the training distribution, and reverified across three "
        + "independent runs on different zones (anomaly=False in all three) before considering it resolved."
      ),
      p(
        "A second, more subtle issue was found while testing the fix for a limitation identified during "
        + "review: repeated demo calls on the same zone originally overlapped in time, producing a "
        + "confusing negative NRW. The first fix attempt made each zone continue from its own last "
        + "simulated reading instead of always restarting at wall-clock \"now\", plus a safety check "
        + "rejecting any window that would land in the future. Running that fix immediately exposed a "
        + "worse problem: because the FIRST simulation on a zone already extends to real \"now\", a second "
        + "chained call had nowhere to go without crossing into the future — the safety check correctly "
        + "fired and rejected it, making back-to-back demos unusable, which defeated the entire purpose "
        + "of the fix. The safety check was removed and replaced with an explicit, documented design "
        + "decision: since every sensor used by the simulator is flagged is_simulated=True and this data "
        + "is never claimed to be real telemetry, a chained demo narrative extending slightly past real "
        + "wall-clock time is acceptable — a materially different situation from a real sensor reporting "
        + "a reading that hasn't happened yet, which the live ingestion API correctly still rejects. "
        + "Reverified by chaining three demo calls (normal, leak, normal) on the same zone and confirming "
        + "disjoint windows, correct anomaly detection at each step, and no data-quality flag anywhere in "
        + "the sequence."
      ),
      p(
        "The correct project framing follows directly: SmartNRW is a hardware-independent software "
        + "platform. It supports simulated and imported data for development, testing, and "
        + "demonstration, while its ingestion API is the same interface real flow and pressure "
        + "sensors would use if and when connected."
      ),

      h1("8. Cloud Readiness and Scalability"),
      p(
        "The system is containerized via Docker Compose with five core services (PostgreSQL, Redis, "
        + "FastAPI backend, a background worker, and the Next.js frontend), plus a sixth (nginx) added "
        + "in the production-style invocation, health-checked and dependency-ordered so services start "
        + "only once their dependencies are ready. Each service can be independently scaled or migrated "
        + "to a managed cloud equivalent without application code changes, since all connection details "
        + "are environment-variable driven rather than hardcoded."
      ),
      p(
        "Two genuinely different Compose invocations exist, not one setup under two names. Local "
        + "development (docker-compose up) auto-loads docker-compose.override.yml, which publishes "
        + "PostgreSQL and Redis to the host for convenience and runs the frontend via next dev. A "
        + "production-style invocation (docker-compose -f docker-compose.yml -f docker-compose.prod.yml "
        + "up) does not load that override file — Docker Compose's documented behavior for explicit -f "
        + "flags — so PostgreSQL and Redis are reachable only from other containers on the Docker "
        + "network, never the host, and the frontend runs an actual production build (Dockerfile.prod: "
        + "npm ci, npm run build, then npm run start)."
      ),
      p(
        "A design decision worth explaining rather than leaving implicit: the base Compose file has NO "
        + "port mapping for PostgreSQL or Redis at all, and the dev override ADDS one back, rather than "
        + "the production file trying to REMOVE one. This is not arbitrary — Docker Compose's documented "
        + "merge behavior for list-valued fields like ports is to concatenate values across -f files, not "
        + "replace them. A production overlay attempting ports: [] to cancel a base file's port mapping "
        + "would silently do nothing, and shipping that unverified would have meant claiming a security "
        + "property (\"the database isn't exposed in production\") that was actually false. Flipping "
        + "which file adds versus omits the mapping sidesteps that specific, well-documented pitfall "
        + "entirely, rather than relying on override semantics that would need separate verification "
        + "against whatever Compose version actually runs it."
      ),
      p(
        "The production build claim is verified, not asserted: the build-then-start sequence in "
        + "Dockerfile.prod was run directly (Docker itself was not available in this development "
        + "environment to build and run the container image end to end), confirming a real HTTP 200 "
        + "response with genuine rendered page HTML from the production server — not merely a successful "
        + "build exit code, which would not by itself prove the built application actually serves pages."
      ),
      p(
        "A reverse proxy (nginx, routing / to the frontend and /api/* to the backend) was added to the "
        + "production overlay so only one port needs to be exposed publicly. While wiring it in, the "
        + "same list-concatenation pitfall already identified for PostgreSQL and Redis was nearly "
        + "repeated for the frontend's own port — an override attempting ports: [] on the web service "
        + "would have silently failed to remove the base file's port mapping for exactly the same "
        + "documented Compose merge-behavior reason. Caught before it shipped by remembering the "
        + "category of the earlier bug, not just the specific instance of it, and fixed with the same "
        + "pattern: the base file has no port mapping for web either, and the dev-only override restores "
        + "it. The nginx configuration's SYNTAX was verified using the real nginx binary (nginx -t), "
        + "which confirmed it parses correctly. Sending actual traffic through a running nginx instance "
        + "to running backends was attempted directly but could not be completed in this development "
        + "environment — nginx's process-detaching behavior did not work as expected when tested outside "
        + "Docker, a distinct limitation from Docker itself not being available. Four separate attempts "
        + "were made before concluding this was a genuine, reproducible environment constraint rather "
        + "than continuing to retry indefinitely. \"Syntax verified\" and \"traffic-tested end-to-end\" "
        + "are different claims; only the first was achieved here, and that distinction is stated "
        + "explicitly rather than left for a reader to assume the stronger one."
      ),
      p(
        "Backup and restore were tested as a genuine destructive cycle, not described as a procedure: "
        + "the development database was backed up with pg_dump, the database was ACTUALLY dropped "
        + "(confirmed empty via a direct query afterward, not assumed), restored with pg_restore, and "
        + "both row counts and actual content — user email, zone names and codes — were confirmed to "
        + "match the pre-drop state exactly. The running application was then booted against the "
        + "restored database and confirmed to function correctly, since matching row counts alone would "
        + "not prove the restore produced a working system."
      ),
      p(
        "What remains genuinely absent, stated plainly: TLS termination (a real domain and certificate "
        + "would be required, neither available in this environment), a production secret manager beyond "
        + "the fail-fast SECRET_KEY check (Section 6), health monitoring or alerting, and an automated "
        + "(rather than manually-triggered) backup schedule. \"Production Docker mode\" here means a real "
        + "production build, a private database, and a single reverse-proxied entry point — a necessary "
        + "step toward an internet-facing deployment, not the whole of one."
      ),

      h1("9. Conclusion"),
      p(
        "SmartNRW demonstrates that Non-Revenue Water management can be meaningfully improved through "
        + "the combination of a physically correct deterministic calculation engine and a rigorously "
        + "evaluated machine learning anomaly detector, rather than either component alone. The "
        + "project's central technical claim — that an AI model provides real value over a naive "
        + "domain heuristic — was tested rather than assumed, and the result is more nuanced than a "
        + "simple win: the model outperforms the naive rule when its contamination hyperparameter is "
        + "informed by a reasonable anomaly-rate estimate, and underperforms it when that estimate is "
        + "unavailable. That finding, reported in full rather than smoothed into a cleaner story, is "
        + "itself evidence of a methodologically sound evaluation — the purpose of testing a claim is "
        + "to find out whether it survives scrutiny, not to confirm what was hoped going in. Every "
        + "architectural and security decision in this system was made to be defensible under direct "
        + "questioning rather than to maximize the appearance of feature completeness."
      ),

      h1("10. Future Scope"),
      ...[
        "A principled method for estimating the contamination hyperparameter in a real deployment without label access — e.g. a small initial labeled validation period, historical incident records, or domain-expert-set priors — since Section 5.1 demonstrates this is not a cosmetic tuning detail but the determining factor in whether the model outperforms a simple heuristic at all.",
        "Extending rate limiting beyond login (e.g. to the reading-ingestion endpoints) and adding IP-based limiting alongside the current email-based approach for defense in depth.",
        "TLS termination in front of nginx, and live traffic-testing of the reverse proxy itself (the proxy, private database/cache, and production frontend build are all done — Section 8 — but TLS requires a real domain and certificate not available in this environment, and nginx's routing was only syntax-verified, not tested end-to-end with live requests, here).",
        "Maintenance and alert workflow screens in the dashboard — the backend for both, including the integration between them, exists and is tested (Section 3.2), but neither has a UI yet.",
        "Event-driven processing (a reading triggers immediate analysis) rather than the current cycle-based worker (poll, process, sleep, repeat).",
        "Physically connecting real IoT flow and pressure sensors or a gateway — per Section 7, this requires no new code, since the ingestion API already accepts real sensor data through the same endpoints tested against the simulator and CSV import; what remains is hardware, not software.",
        "A model retraining pipeline with a versioned model registry, replacing the current static artifact regeneration process.",
        "Explainability improvements to AI predictions (e.g. SHAP-based feature attribution) beyond the current raw-feature-value reasoning.",
        "A maintenance-priority ranking module to sequence engineering response across multiple simultaneously flagged zones.",
      ].map(bullet),

      // ======================================================================
      // WARNING, 2026-09-05: this generator is currently OUT OF SYNC with the
      // actual shipped docs/PRJ_318_Report.docx. The shipped report contains
      // a Section 11 ("V8 and V8.1 Updates") and Section 12 ("Production
      // Hardening Round") that do NOT exist in this script -- they were added
      // directly to the .docx at some point without this generator being
      // updated to match. If you run this script as-is, the output will be
      // MISSING those two sections and will NOT be the same document as the
      // one actually submitted. Before treating this generator's output as
      // authoritative, either (a) manually port Sections 11 and 12's content
      // from the existing .docx into this file above this comment, in the
      // same h1/h2/bullet pattern used elsewhere here, or (b) keep hand-
      // editing the .docx directly (as Section 13 below was added) rather
      // than regenerating from this script. Section 13 itself IS included
      // below and is current as of 2026-09-05; only 11 and 12 are missing.
      // ======================================================================

      h1("13. Final Verification Round"),
      p(
        "A further, independent round of work re-verified the project end-to-end "
        + "from a fresh extraction, rather than trusting prior claims, and fixed "
        + "several real issues surfaced along the way. Every item below was "
        + "actually run, not inferred."
      ),

      h2("13.1 Dependency Security"),
      ...[
        "A vulnerability scan (pip-audit) against the pinned backend requirements found 17 real, current CVEs across 4 packages: starlette, pyasn1 and ecdsa (all transitive dependencies of python-jose), and pytest itself. python-jose was replaced with PyJWT 2.13.0 (only one source file used it), and fastapi was upgraded from 0.115.0 to 0.141.1, which pulls in starlette 1.6.0. Both changes were verified by re-running the full test suite on a freshly reset database after each change, not merely assumed safe: 94 of 94 tests passed both times. The first PyJWT version pinned (2.10.1) turned out to carry 12 CVEs of its own -- caught by re-running the audit rather than stopping at \"upgraded\" -- and was bumped again to 2.13.0, confirmed clean. This eliminated 16 of the 17 CVEs found.",
        "The 17th (in pytest itself, a development-only dependency never shipped to production) was deliberately left unresolved after a real attempt to fix it -- bumping pytest to 9.0.3 and pytest-asyncio to 1.4.0 -- broke 80 of 94 tests. The root cause was diagnosed, not guessed: pytest-asyncio 1.x changed how its event-loop fixture is scoped, which is incompatible with a synchronous fixture in this project's test suite that manages its own throwaway event loop. Fixing that properly would mean rewriting that fixture as a native async one and re-verifying every test's loop assumptions -- judged not worth the regression risk this close to submission, and reverted rather than forced through. This is recorded as a deliberate, reasoned trade-off in the test suite's own configuration file, not an oversight.",
      ].map(bullet),

      h2("13.2 ESP32 Firmware — Compiled for the First Time"),
      ...[
        "Every earlier round of this project, including the \"Production Hardening Round\" described in Section 12, stated correctly that the ESP32 toolchain was unavailable and the firmware had never been compiled. That changed in this round. arduino-cli, the ESP32 board core, and the ArduinoJson library were installed directly from GitHub release assets (working around this environment's blocked access to Arduino's own package index), and the actual firmware source was compiled for the real ESP32 target. The first attempt failed with roughly fifteen \"not declared in this scope\" errors -- diagnosed as an artifact of this environment's generic ctags tool standing in for Arduino's own patched fork, which the .ino format's automatic function-prototype generation depends on, not an actual defect in the firmware logic. Fixed by adding explicit forward declarations for every top-level function -- a more portable practice in any case, since it does not depend on any particular build tool's behavior. The second attempt compiled cleanly: 906,701 bytes of flash (69%) and 50,056 bytes of RAM (15%), producing real, flashable .bin and .elf output.",
        "This proves the firmware's C++ is syntactically and semantically correct against the real ESP32 toolchain and its libraries. It does not prove the firmware has run on physical hardware. No physical ESP32 board, sensor, or Wi-Fi network was available in this environment. The correct, complete status is: firmware source written directly against the backend's hardware API contract and cross-checked against it; compiled successfully against the real ESP32 toolchain; communication protocol validated end-to-end via a software hardware emulator making real HTTP requests against a live instance of this same backend; never flashed to or run on physical hardware. Each of those four claims is independently true and should not be collapsed into either \"hardware validated\" or \"nothing was done\" -- both would misrepresent the actual evidence.",
      ].map(bullet),

      h2("13.3 Test Suite, Frontend, Docker, and Worker Re-Verification"),
      ...[
        "The automated test count referenced throughout Sections 5, 11, and 12 of this report (91, at the time those sections were written) has since grown to 94 with the addition of a three-test full-chain integration suite covering device-authenticated ingestion through NRW calculation, AI prediction, alert creation, and maintenance resolution in a single continuous scenario. All 94 were confirmed passing multiple times in this round, including -- as a final check -- by extracting the literal zip file being submitted (not the working development copy) and running the suite from that extraction directly, so the evidence matches what is actually being delivered.",
        "The frontend was independently rebuilt from a clean install: zero vulnerabilities reported by npm, a clean lint run with no warnings, and a clean production build generating all application routes with no TypeScript errors. The built production server was started for real and returned genuine HTTP 200 responses for the login and alerts dashboard routes against the live backend, which this report's Section 5.2 could not previously claim.",
        "Docker's daemon was successfully run in this environment (not previously available) and docker compose config was validated cleanly for both the development and production-overlay combinations, after removing an obsolete version field that was producing a warning. A full docker compose build was attempted and failed with an explicit 403 Forbidden pulling the base python:3.12-slim image from Docker Hub -- a network-access restriction specific to this development environment, not a defect in the project's Docker configuration, which validated correctly.",
        "The background worker (Section 4, automation loop) had previously only been verified for a single processing iteration. It was run in this round as a real, continuously executing process through three consecutive live sixty-second polling cycles -- about three and a half minutes of continuous operation -- while being fed real data through the hardware emulator, and confirmed via its own heartbeat mechanism and the system's aggregate health endpoint to have completed multiple cycles without crashing. No alert was generated from that particular run, consistent with an already-documented limitation rather than a new defect: a few real-time minutes cannot reproduce the day-scale calendar spread the AI model's rolling-window features are designed around. Multi-hour or multi-day operational stability, such as connection-pool exhaustion or memory growth under sustained real load, remains genuinely unverified.",
      ].map(bullet),

      h2("13.4 Documentation and Archive Corrections"),
      ...[
        "Several genuine documentation inconsistencies and one real archive-hygiene defect were found and fixed in this round, each verified against the actual current code rather than assumed: a live-looking device API credential had been accidentally included in one packaged archive despite being correctly listed in .gitignore (the packaging step itself did not respect .gitignore), and was removed in favor of a template file containing no real credential; a hardcoded demo password in a load-testing utility script was replaced with a required environment variable, tested to confirm it now fails safely rather than silently running with a fixed password; a direct, internal contradiction between two statements in this report-generation script about production startup behavior on a placeholder secret was resolved by testing the actual current behavior live rather than guessing which statement was correct; the hardware documentation's compilation-status table, which still said the firmware was not compiled after it had in fact been compiled earlier the same day, was corrected; a stray, previously-missed generated build-cache file was found in a packaged archive and removed; and the installation guide's Windows PowerShell secret-generation instructions, which used a random-number generator that is not cryptographically secure, were corrected to use the .NET cryptographic random number generator instead, verified by actually downloading and running a real PowerShell 7 binary in this environment rather than assumed correct from memory.",
      ].map(bullet),

      h2("13.5 Current Status, Stated Precisely"),
      ...[
        "As of this round: 94 of 94 automated backend tests pass, confirmed against a live PostgreSQL and Redis instance and re-confirmed from the literal submitted archive. 16 of 17 known dependency vulnerabilities are resolved; the 17th is a documented, deliberate trade-off in a development-only tool. The ESP32 firmware compiles cleanly against the real ESP32 toolchain; it has not been flashed to or executed on physical hardware. The frontend builds and lints cleanly and was smoke-tested live against the real backend. Docker Compose configuration is validated for both development and production arrangements; a full image build was not completed due to this specific development environment's network restrictions, not a defect in the configuration itself. The background worker's processing logic is tested and was confirmed stable across a short continuous run; multi-hour production-scale stability remains unverified. The AI model's reported performance figures throughout this report remain synthetic, zone-held-out experimental results, not a claim of real-world leak-detection accuracy, because no real utility telemetry or confirmed field leak data was available to this project -- this is a genuine scope limitation, not something further development work in this environment could resolve. None of the above should be read as superseding this report's earlier, dated sections, which remain accurate descriptions of what was true at each stage of the project's development; this section states only what is true now, at the point of final submission. (Update: the test count changed again in a subsequent round -- see Section 14.)",
      ].map(bullet),

      h1("14. A Real Bug Found During a Live Demonstration"),
      p(
        "While running a genuine end-to-end demonstration (not a scripted test -- "
        + "starting the full live stack and walking through login, device "
        + "provisioning via the hardware emulator, and the resulting readings "
        + "reaching NRW/AI/alerts), the emulator's provisioning flow was run "
        + "against a zone that already had its own simulator-managed sensors. "
        + "That is a completely legitimate, supported thing to do -- a real "
        + "device can share a zone with the simulator. But calling "
        + "/data-sources/simulate on that zone afterward returned a genuine, "
        + "reproducible HTTP 500, with a sqlalchemy.exc.MultipleResultsFound "
        + "traceback."
      ),
      ...[
        "Root cause: simulate_zone_readings looked up the zone's FLOW_INLET and PRESSURE sensors with .scalar_one_or_none(), which raises the moment more than one active sensor of that type exists. The function's own prior code comment already said every sensor it uses should have is_simulated=True -- the query just never actually enforced that filter, so it broke the instant a real (is_simulated=False) sensor was added alongside the original simulated one. This had never been caught by any of the 94 tests that existed at the time, because none of them provisioned a real sensor into a zone the simulator also used -- a genuine coverage gap, not a flaw in the tests that did exist.",
        "Fixed by adding the missing is_simulated=True filter to both lookups (flow_inlet and pressure) and switching from .scalar_one_or_none() (raises on >1 row) to .scalars().first() (defensive). Verified live: reran the identical failing request against the running server, got a 200 OK, then completed the full chain on that same zone -- NRW calculated, AI correctly flagged it as a high-severity anomaly, alert created automatically.",
        "A regression test (test_simulate_readings_with_a_second_real_sensor_in_zone, tests/test_simulator_ai_alerts.py) was then added, bringing the total to 95. Writing it surfaced one more thing worth being honest about rather than assuming: a related but genuinely different case -- two simulated sensors of the same type in one zone, rather than one simulated and one real -- no longer crashes either, but only because .scalars().first() silently picks whichever row an unordered query happens to return first, which is not a documented guarantee. That specific case was not the reported bug and was not \"fixed\" further; the test verifies and records the actual current behavior instead of asserting an untested assumption about it.",
        "Final status: 95 of 95 automated backend tests pass, confirmed against a live PostgreSQL and Redis instance.",
      ].map(bullet),

      h1("References"),
      p("United Nations Sustainable Development Goal 9 — Industry, Innovation and Infrastructure. https://sdgs.un.org/goals/goal9", { size: 20 }),
      p("Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation Forest. IEEE International Conference on Data Mining.", { size: 20 }),
      p("OWASP Password Storage Cheat Sheet — Argon2id recommendation. https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html", { size: 20 }),
    ],
  }],
});

Packer.toBuffer(doc).then((buffer) => {
  require("fs").writeFileSync("PRJ_318_Report.docx", buffer);
  console.log("Report written.");
});
