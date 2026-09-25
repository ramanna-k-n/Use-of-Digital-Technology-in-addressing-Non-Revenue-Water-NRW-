# CSE7102 — Mini Project Review 2: Presentation & Viva Guide

**Project Code:** PRJ_318  
**Project Title:** Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**System Name:** SmartNRW: An AI-Enabled Digital Framework for Addressing Non-Revenue Water  
**Department:** School of Computer Science and Engineering, Presidency University, Bengaluru  
**Project Guide:** Dr. Sudha P  
**Status:** Guide-Approved for Review-2  

**Team Members:**
1. **Darshan V** — *Architecture, Deterministic NRW Engine & Backend Orchestration*
2. **Kavana R** — *AI Anomaly Detection, Feature Engineering & Experimental Evaluation*
3. **Lakshmanna K N** — *IoT/Hardware Emulator Integration, Security & System Verification*

---

## 1. Review 2 Presentation Deck (12 Slides)

### Slide 1: Title & Administrative Metadata
* **Title:** SmartNRW: An AI-Enabled Digital Framework for Addressing Non-Revenue Water (NRW)
* **Subtitle:** CSE7102 — Mini Project Review 2 Presentation
* **Team Members:** Darshan V, Kavana R, Lakshmanna K N
* **Guide:** Dr. Sudha P, School of CSE, Presidency University
* **Thematic Area:** Digital Water Networks, Applied Machine Learning, IoT & Sustainable Infrastructure (UN SDG 9)
* **Speaker:** Darshan V (0:00 – 0:45)
* **Key Talking Points:**
  - Introduce the team, guide, and project code PRJ_318.
  - State the mission: building an end-to-end, reproducible digital prototype that solves the fragmented monitoring of Non-Revenue Water.

---

### Slide 2: Industrial Context & Problem Statement
* **The Challenge:** Non-Revenue Water (NRW) is water extracted, treated, and pumped into the municipal distribution network but lost before reaching paying consumers.
* **Global & Economic Impact:** World Bank studies show that 30–50% of treated water is lost globally in developing urban systems, costing billions annually and causing critical supply shortages.
* **Root Causes:**
  - *Physical Losses:* Underground pipe bursts, joint leakage, pressure transients.
  - *Commercial Losses:* Metering inaccuracy, unauthorized consumption / illegal tappings, data handling errors.
* **The Problem:** Conventional utility practices rely on slow, manual meter auditing and reactive complaints. By the time a leak is located, massive volumes are already lost.
* **Speaker:** Darshan V (0:45 – 1:30)

---

### Slide 3: Project Objectives & Scope for Review-2
* **Primary Objective:** Build a complete, software-first digital monitoring pipeline connecting sensor ingestion to deterministic NRW balance, ML anomaly detection, operational alerts, and maintenance tracking.
* **Measurable Deliverables for Review 2:**
  - [x] Ingest & validate sensor data with unit normalization and plausible-range checks.
  - [x] Time-series flow integration for physical NRW accounting.
  - [x] Unsupervised Isolation Forest model with 4 engineered diagnostic features.
  - [x] Zone-held-out ML validation comparing against a domain heuristic baseline.
  - [x] Software hardware emulator simulating sensor telemetry, outages, and local buffering.
  - [x] Role-Based Access Control (RBAC), Argon2 password hashing, and Redis rate limiting.
  - [x] 94/94 automated backend tests verified.
* **Speaker:** Darshan V (1:30 – 2:15)

---

### Slide 4: End-to-End System Architecture
* **High-Level Data Pipeline:**
  $$\text{Sensors / Emulator / ESP32} \longrightarrow \text{Ingestion \& Validation} \longrightarrow \text{PostgreSQL} \longrightarrow \text{NRW Engine} \longrightarrow \text{AI Anomaly Detector} \longrightarrow \text{Alerts} \longrightarrow \text{Maintenance Workflow} \longrightarrow \text{Dashboard}$$
* **Component Architecture:**
  - **Backend API:** FastAPI (asynchronous, OpenAPI-documented, SQLAlchemy 2.0 asyncpg).
  - **Data Persistence:** PostgreSQL 16 with relational schema and Alembic migrations.
  - **Coordination & Cache:** Redis 7 for rate limiting, device throttling, and worker heartbeats.
  - **Background Worker:** Decoupled asynchronous worker executing batch NRW calculations and ML inference.
  - **Frontend:** Next.js 16 (App Router), React 18, TypeScript, Tailwind CSS, Recharts.
  - **Containerization:** Multi-service Docker Compose configuration with NGINX reverse proxy.
* **Speaker:** Darshan V (2:15 – 3:15)

---

### Slide 5: Deterministic NRW Calculation Engine
* **Physical Principle:** Volume is the definite time integral of flow rate ($Q$), not a naive sum of instantaneous sample points.
* **Trapezoidal Integration Formula:**
  $$V_i = \left(\frac{Q_i + Q_{i+1}}{2}\right) \times \Delta t_i$$
  where $Q$ is flow rate in L/min and $\Delta t$ is elapsed duration in minutes.
* **Water Balance Equation:**
  $$\text{NRW Volume} = \text{Total Input Volume} - \text{Authorized Billed Consumption}$$
  $$\text{NRW \%} = \left(\frac{\text{NRW Volume}}{\text{Total Input Volume}}\right) \times 100$$
* **Verification Example:**
  - In a verified test case: $19,500\text{ L input} - 15,000\text{ L consumption} = 4,500\text{ L NRW}\ (23.08\%)$.
  - Negative NRW values (caused by metering lag or meter clock drift) are flagged with data-quality warnings rather than silently obscured.
* **Speaker:** Darshan V (3:15 – 4:00)

---

### Slide 6: AI-Enabled Anomaly Detection & Feature Engineering
* **Why Isolation Forest?**
  - Leaks and bursts are statistical anomalies (few and different).
  - Isolation Forest partitions feature space recursively; anomalous points isolate with short tree path lengths.
  - Completely unsupervised during model fitting—does not require leak labels during utility deployment.
* **Four Engineered Domain Features:**
  1. `nrw_percentage`: Immediate water-balance loss percentage.
  2. `night_flow_ratio`: Ratio of Minimum Night Flow (02:00–04:00) to daytime average flow. *(Primary indicator: legitimate use drops overnight; physical leaks run 24/7).*
  3. `pressure_bar`: Average hydraulic zone pressure in bar. *(Pipe bursts cause sudden pressure drops).*
  4. `nrw_deviation_from_rolling`: Absolute deviation of today's NRW from a 7-day rolling baseline. *(Note: current observation is rigorously excluded from its own rolling window to avoid leakage).*
* **Speaker:** Kavana R (4:00 – 5:00)

---

### Slide 7: Dataset & Zone-Held-Out Evaluation Methodology
* **Dataset Characteristics:**
  - Synthetic dataset of 10,800 daily records (60 zones over 180 days).
  - Modeled with realistic diurnal consumption patterns, weekend variance, and gradual-onset leaks.
* **Zone-Held-Out Split (Preventing Data Leakage):**
  - **Training Set:** 42 zones (7,560 rows) — model learns baseline multi-dimensional distributions.
  - **Testing Set:** 18 zones (3,240 rows) — completely unseen zones evaluated.
  - *Methodological Rigor:* We split by entire zones, NOT random rows! Random row splits leak temporal patterns from the same leak event.
* **Speaker:** Kavana R (5:00 – 5:45)

---

### Slide 8: Evaluation Results & Transparent Baseline Comparison
* **Experimental Results Matrix:**

| Configuration | Precision | Recall | F1 Score | Scientific Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **Label-Informed Contamination** ($\gamma = 0.0868$) | 0.9238 | 0.9238 | **0.9238** | Upper-bound benchmark when historical leak prevalence is known. |
| **Fixed 5% Contamination** ($\gamma = 0.0500$) | **0.9922** | 0.5695 | 0.7236 | True cold-start deployment setting; zero false alarms, misses small leaks. |
| **Naive Baseline Rule** ($\text{NRW} > 15\%$) | 0.6677 | **0.9910** | 0.7978 | Simple threshold heuristic; catches leaks but causes 110 false alarms. |

* **Honest Evaluation Insight:**
  - Isolation Forest with label-informed tuning achieves an F1 of 0.9238 (+12.6% over baseline).
  - In a pure cold-start setting (fixed 5%), the naive heuristic beats the model on F1 (0.7978 vs 0.7236).
  - *We report this honestly in our paper:* ML requires calibration to outperform simple domain thresholds.
* **Speaker:** Kavana R (5:45 – 6:45)

---

### Slide 9: IoT Integration & Hardware Gateway Emulator
* **ESP32 Gateway Firmware:**
  - Developed in C++ using Arduino/ESP-IDF framework for ESP32 microcontroller.
  - Implements NTP time synchronization, offline flash ring buffering, Wi-Fi reconnection, and SHA-256 device key authentication.
  - Successfully compiled against the official ESP32 toolchain.
* **Python Software Hardware Emulator:**
  - Implemented in `tools/hardware_emulator/gateway_emulator.py`.
  - Connects to the real live backend API `/api/v1/readings/batch`.
  - Simulates an 8-cycle leak scenario, 2-cycle network outage, local queue buffering, and buffer flushing upon recovery.
  - Successfully injected an invalid reading (flow > 10,000 L/min) and verified the API rejected it (HTTP 422).
* **Speaker:** Lakshmanna K N (6:45 – 7:30)

---

### Slide 10: Security Controls, RBAC & Cloud-Ready Architecture
* **Industrial-Grade Security Features:**
  - **Authentication:** Short-lived JWT access tokens with secure HMAC signing.
  - **Password Security:** Argon2 password hashing (OWASP recommended standard).
  - **Role-Based Access Control (RBAC):** Strict hierarchy (`admin`, `engineer`, `viewer`).
  - **Rate Limiting:** Redis-backed sliding-window rate limiting on login and ingestion endpoints.
  - **Device Credentials:** API keys generated via `secrets.token_hex(32)`, stored hashed as SHA-256.
  - **Audit Logging:** Every administrative and operational action recorded to `audit_logs` table.
* **Containerized Deployment:**
  - Docker Compose topology with NGINX reverse proxy, separated backend, database, cache, and frontend.
  - Dev/Prod configuration separation via `docker-compose.override.yml`.
* **Speaker:** Lakshmanna K N (7:30 – 8:15)

---

### Slide 11: Comprehensive Verification Matrix
* **Summary of Tested vs Untested Capabilities:**

| Item | Result | Verification Proof |
| :--- | :---: | :--- |
| **Backend Automated Tests** | **94/94 PASS** | Dedicated PostgreSQL test DB + Redis test DB |
| **Python Syntax Compilation** | **PASS** | `compileall` clean across API, worker, ML, and tools |
| **Docker Compose Config** | **PASS** | Validated with `yaml.safe_load` across all environments |
| **Hardware Ingestion API** | **PASS** | Live HTTP 201 responses accepting batch telemetry |
| **Fault Rejection** | **PASS** | Out-of-bounds readings rejected; sensor flagged faulted |
| **Outage Buffering** | **PASS** | 6 readings held during outage, flushed upon recovery |
| **ESP32 Firmware** | **PASS** | Clean build with `espressif/idf` toolchain (Compile-only) |
| **Physical Sensor Deployment**| *Not Tested* | Honest limitation: tested via software emulator |
| **Public Cloud Deployment** | *Not Tested* | Honest limitation: cloud-ready, tested locally in Docker |

* **Speaker:** Lakshmanna K N (8:15 – 9:00)

---

### Slide 12: Alignment with SDG 9 & Conclusion
* **UN Sustainable Development Goal 9 Alignment:**
  - *Target 9.1 & 9.4:* Developing resilient, sustainable infrastructure through digital transformation and resource efficiency.
  - SmartNRW reduces municipal treated water loss, conserving energy and public capital.
* **Project Status for Review 2:**
  - Core software platform, deterministic calculation engine, AI models, and emulator are fully verified.
  - All claims strictly bounded: we claim "cloud-ready", not "cloud-deployed"; we claim "prototype anomaly detection", not "certified physical leak diagnostic".
* **Deliverables Submitted:**
  1. Guide-Approved Research Paper (`docs/SmartNRW_Research_Paper.docx`, `docs/RESEARCH_PAPER.md`)
  2. Complete Engineering Project Report (`docs/PRJ_318_Report.docx`)
  3. Source Code with 94 passing automated tests & hardware emulator.
* **Speaker:** Darshan V (9:00 – 9:45)

---

## 2. Review 2 Live Demonstration Script

When the evaluators ask to see the system working, follow this exact sequence:

```powershell
# ============================================================
# STEP 1: Demonstrate the Machine Learning Model Training & Evaluation
# ============================================================
cd c:\Users\harsh\Downloads\smart-nrw
python ml/training/train_model.py

# Point out to evaluators:
# 1. 42 training zones, 18 held-out test zones.
# 2. Both label-informed (F1 = 0.9238) and label-independent (F1 = 0.7236) are shown.
# 3. Naive threshold baseline (F1 = 0.7978) comparison is displayed transparently.

# ============================================================
# STEP 2: Demonstrate the Research Paper and Documentation Assets
# ============================================================
python scripts/generate_paper.py

# Show generated files in docs/:
# - docs/SmartNRW_Research_Paper.docx
# - docs/RESEARCH_PAPER.md
# - docs/PRJ_318_Report.docx

# ============================================================
# STEP 3: Demonstrate the Hardware Gateway Emulator
# ============================================================
# Show the code in tools/hardware_emulator/gateway_emulator.py
# Explain how it authenticates with SHA-256 device keys, buffers during simulated outages,
# and recovers cleanly.
```

---

## 3. Review 2 Evaluator Q&A Defense Cheat-Sheet

### Q1: Why did you choose Isolation Forest over supervised models like XGBoost or deep learning like LSTM?
> **Answer (Kavana R):**  
> "In real municipal water networks, confirmed leak labels are extremely scarce, delayed, and noisy. Training a supervised classifier like XGBoost would require thousands of accurately labeled leak episodes that most utilities do not have. Isolation Forest is unsupervised—it learns the multi-dimensional envelope of normal behavior and isolates anomalies based on tree path length. While an LSTM can capture temporal patterns, it requires orders of magnitude more training data and computational overhead, making Isolation Forest an ideal, lightweight, and interpretable choice for edge/worker execution."

### Q2: Why does the label-independent configuration have a lower F1 (0.7236) than the naive baseline (0.7978)?
> **Answer (Kavana R):**  
> "Isolation Forest requires a contamination parameter that defines what percentage of observations are considered anomalous. When set to a fixed 5% without access to ground truth, the model becomes conservative—it achieves near-perfect precision (0.9922, only 1 false positive), but lower recall (0.5695), because the actual synthetic leak prevalence was 8.68%. In contrast, the naive baseline flags any NRW > 15%, giving high recall (0.9910) at the cost of 110 false alarms. We explicitly report both results in our research paper to demonstrate scientific honesty: an unsupervised model's F1 score is sensitive to the contamination hyperparameter."

### Q3: Did you deploy this on AWS/GCP and connect physical sensors?
> **Answer (Lakshmanna K N):**  
> "No, and we are completely transparent about this boundary in Section 12 of our paper. We claim the system is *cloud-ready* because all components (FastAPI, PostgreSQL, Redis, Worker, Next.js, NGINX) are containerized using Docker Compose with environment-based configuration and reverse proxying. For IoT, we wrote and compiled the C++ firmware for the ESP32, and built a Python software hardware emulator that tests the exact same REST API, network outages, offline buffering, and telemetry validation. Physical field deployment and public cloud hosting remain future work."

### Q4: How do you compute NRW? Is it just subtracting meter readings?
> **Answer (Darshan V):**  
> "NRW calculation is continuous and physics-based. Flow sensors transmit flow rates ($Q$) in liters per minute or liters per second. Our calculation engine applies trapezoidal integration over time intervals $\Delta t$ to compute the true cumulative input volume $V_i = \frac{Q_i + Q_{i+1}}{2} \times \Delta t_i$. We then subtract authorized billed consumption to obtain NRW Volume and divide by input volume to get NRW percentage. Furthermore, our engine checks for data-quality anomalies, such as negative NRW resulting from clock drift, and flags them."

### Q5: How is security handled on the IoT gateway interface?
> **Answer (Lakshmanna K N):**  
> "IoT gateways authenticate using high-entropy 256-bit API keys generated via cryptographically secure random generators. These keys are displayed only once upon admin registration and stored in PostgreSQL as SHA-256 hashes. Ingestion endpoints are protected by Redis-backed rate limiting. Additionally, every reading is validated against physical bounds (e.g., flow $\le 10,000\text{ L/min}$, pressure $\le 25\text{ bar}$), and out-of-bounds readings mark the sensor as faulted, requiring three consecutive clean readings to recover."

### Q6: How does this project contribute to UN Sustainable Development Goal 9?
> **Answer (Darshan V):**  
> "SDG 9 focuses on Industry, Innovation, and Infrastructure, specifically Target 9.1 (resilient infrastructure) and Target 9.4 (upgrading infrastructure to make it sustainable with increased resource-use efficiency). By transforming manual, reactive water-loss audits into continuous digital monitoring with automated AI anomaly scoring and maintenance workflows, SmartNRW provides the software infrastructure utilities need to conserve water and prevent massive distribution losses."
