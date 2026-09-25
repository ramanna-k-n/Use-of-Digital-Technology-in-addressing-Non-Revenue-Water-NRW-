# SMARTNRW: AN AI-ENABLED DIGITAL FRAMEWORK FOR ADDRESSING NON-REVENUE WATER (NRW)

**Research Paper Draft for CSE7102 — Mini Project Review 2**  
**Project:** PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  
**Status:** GUIDE-APPROVED FOR REVIEW-2  

**Authors:**  
**Darshan V** &bull; **Kavana R** &bull; **Lakshmanna K N**  
*School of Computer Science and Engineering, Presidency University, Bengaluru, India*  

**Project Guide:**  
**Dr. Sudha P**, *School of Computer Science and Engineering, Presidency University, Bengaluru, India*  

---

## Abstract

Non-Revenue Water (NRW) represents water entering a distribution system that is not ultimately accounted for as billed or authorized consumption. Effective NRW management requires timely measurement, data validation, anomaly identification and operational follow-up. This paper presents **SmartNRW**, an end-to-end digital prototype designed to support NRW monitoring through water-flow, pressure and consumption data, deterministic NRW computation, machine-learning-based anomaly detection, automated alerts and maintenance tracking. The implementation combines a FastAPI backend, PostgreSQL, Redis, a background worker, a Next.js dashboard, containerized deployment configuration, ESP32 gateway firmware and a software hardware emulator. The NRW engine integrates time-series flow measurements to estimate input volume and compares this with consumption data. An Isolation Forest model uses four engineered features—NRW percentage, night-flow ratio, pressure and deviation from a rolling NRW baseline—to identify anomalous zone behavior. The model was evaluated on a synthetic dataset of 10,800 records from 60 zones over 180 days using a zone-held-out split. The label-informed configuration achieved an F1 score of 0.9238, while a fixed 5% contamination configuration achieved 0.7236, compared with 0.7978 for a simple NRW-threshold baseline. These results indicate that the prototype can demonstrate anomaly-detection behavior under controlled synthetic conditions, but they do not establish field-validated leak-detection accuracy. The software hardware emulator was also verified against the real API, including ingestion, heartbeat, outage buffering/recovery and invalid-data rejection. The system is cloud-deployable through containers, but the submitted prototype was not deployed to a public cloud and physical ESP32/sensor validation was not performed.

**Keywords:** Non-Revenue Water, NRW, Artificial Intelligence, Isolation Forest, IoT, Smart Water Networks, Anomaly Detection, Digital Water Management, Docker, SDG 9

---

## 1. Introduction

Non-Revenue Water is commonly used to describe water that is supplied to a distribution system but is not billed to consumers. It can include physical losses such as leakage and commercial losses such as inaccurate metering or unbilled consumption [1], [2]. Because utilities must produce, treat and distribute water before these losses are identified, reducing NRW can improve operational efficiency, resource conservation and financial performance. The World Bank has highlighted the scale and economic significance of water losses and the need for improved water-loss management [1].

Traditional NRW management often depends on periodic measurements, manual inspection and operational experience. Digital water systems increasingly combine sensors, communications, databases and analytics to provide more continuous visibility. Recent reviews report the use of pressure and acoustic sensing for online hydraulic analysis, leak management and asset management, while machine-learning methods are increasingly used for anomaly detection in smart metering networks [3], [4].

The objective of SmartNRW is not to replace utility engineering or field investigation. Instead, the project provides a software-first prototype that connects digital water measurements to a repeatable workflow: validate readings, calculate NRW, detect anomalous conditions, generate alerts and track maintenance. The design also includes an IoT integration path through device authentication, an ESP32 gateway firmware implementation and a software hardware emulator.

### 1.1 Problem Statement

Water utilities need timely and reliable information about water entering a distribution zone, authorized or billed consumption, abnormal flow behavior and pressure conditions. When these data are fragmented, delayed or manually processed, potentially important changes may be harder to identify and operational follow-up may be disconnected from the measurements. The project therefore addresses the problem of building a digital monitoring and decision-support prototype for NRW measurement and anomaly identification.

### 1.2 Objectives

- Collect and validate water-flow, pressure and consumption readings through an authenticated digital ingestion interface.
- Calculate zone-level NRW volume and NRW percentage from time-series measurements.
- Use machine learning to identify anomalous zone behavior associated with unusual NRW-related patterns.
- Automate alert generation and connect alerts to maintenance and resolution workflows.
- Provide a dashboard for monitoring zones, sensors/devices, alerts, maintenance and system status.
- Provide a secure IoT integration mechanism suitable for future physical sensor deployment.
- Evaluate the prototype using automated software tests, controlled emulator scenarios and synthetic zone-held-out ML evaluation.

### 1.3 Contribution of the Project

- A complete digital pipeline from reading ingestion to NRW calculation, anomaly scoring, alerting and maintenance tracking.
- A deterministic time-based NRW calculation engine rather than a purely visual or simulated dashboard.
- An Isolation Forest anomaly-detection component with an explicit comparison against a simple NRW-threshold baseline.
- A software hardware emulator that communicates with the actual backend API and exercises device authentication and failure scenarios.
- Security controls including JWT authentication, Argon2 password hashing, role-based authorization, rate limiting, device keys, validation and audit logging.
- A containerized architecture that is suitable for cloud deployment, while clearly distinguishing cloud readiness from an actual public-cloud deployment.

---

## 2. Background and Related Work

The water sector has increasingly adopted digital monitoring, smart metering and data-driven analysis. A systematic review of smart water networks found that pressure sensors are used for online hydraulic modelling and leak management, while acoustic sensing has been applied to leak detection and proactive asset management [3]. A systematic review of machine-learning applications in smart water metering networks similarly identifies anomaly detection as an important application and emphasizes the importance of data availability for reliable models [4].

Cloud-based machine-learning approaches have also been investigated for leakage assessment and management, demonstrating the feasibility of combining flow and pressure instrumentation, smart metering and centralized analytics [5]. More broadly, IoT-based water-management research has proposed architectures combining sensors, controllers, communication and analytics to support remote monitoring [6]. These studies motivate the architectural direction of SmartNRW, but the present project intentionally remains a BTech-scale prototype rather than a field-deployed utility platform.

For anomaly detection, Isolation Forest is appropriate for a prototype in which anomalous observations are relatively rare and explicit anomaly labels are not required during model fitting. The method isolates observations through randomized partitioning and is designed specifically for anomaly detection [7]. SmartNRW uses this method on engineered NRW-related features rather than claiming that the model directly diagnoses a physical leak.

### 2.1 Research Gap Addressed by the Prototype

The project focuses on integration rather than proposing a new machine-learning algorithm. The practical gap addressed is the connection of multiple functions that are often treated separately in student prototypes: validated digital ingestion, deterministic NRW accounting, anomaly scoring, operational alerts and maintenance tracking. The project also emphasizes reproducible testing and explicit limitations so that synthetic evaluation results are not presented as field performance.

---

## 3. System Architecture and Methodology

The implemented SmartNRW end-to-end processing pipeline is structured as follows:

```
Sensor / Software Emulator / ESP32
                 ↓
     Validation & Normalization
                 ↓
            PostgreSQL
                 ↓
          NRW Calculation
                 ↓
       AI Anomaly Detection
                 ↓
               Alert
                 ↓
            Maintenance
                 ↓
            Resolution
                 ↓
             Dashboard
```

The backend is implemented with Python/FastAPI and asynchronous SQLAlchemy access to PostgreSQL. Redis is used for rate limiting, throttling and worker coordination. A separate background worker periodically processes new readings and performs NRW and anomaly analysis. The frontend is implemented using Next.js, React and TypeScript. Docker Compose defines the main services, with NGINX available in the production-oriented configuration.

### 3.1 Data Ingestion and Validation

The IoT ingestion interface accepts batches of readings authenticated using a device key. Device keys are generated using a cryptographically secure random generator, stored as SHA-256 hashes and returned only at registration. The ingestion layer validates sensor identity, timestamps, units, values and plausible operating ranges. Duplicate client reading identifiers are protected by database uniqueness constraints and race-safe handling.

The emulator verification demonstrated that invalid data are rejected rather than silently interpreted. In the verified leak scenario, an intentionally invalid flow value was rejected because its normalized value exceeded the configured plausible range.

### 3.2 NRW Calculation

Input volume is estimated from time-series flow measurements using trapezoidal integration. For consecutive measurements $i$ and $i+1$, the volume contribution is calculated as:

$$V_i = \left(\frac{Q_i + Q_{i+1}}{2}\right) \times \Delta t_i$$

where $Q$ is flow rate and $\Delta t$ is the elapsed time converted to compatible units.

NRW volume is then represented as:

$$\text{NRW Volume} = \text{Input Volume} - \text{Authorized / Billed Consumption}$$

and NRW percentage is calculated as:

$$\text{NRW \%} = \left(\frac{\text{NRW Volume}}{\text{Input Volume}}\right) \times 100$$

The implementation also records data-quality conditions such as negative calculated NRW rather than silently presenting them as normal values. A controlled verification case used 19,500 L of input and 15,000 L of consumption, producing 4,500 L of NRW and 23.08% NRW.

### 3.3 AI Anomaly Detection

The machine-learning component uses Isolation Forest. Four features are supplied to the model:
1. **NRW percentage** ($\text{NRW \%}$)
2. **Night-flow ratio** (ratio of night flow between 02:00–04:00 to average daytime flow)
3. **Pressure in bar**
4. **Deviation of current NRW value from a rolling baseline** ($\Delta \text{NRW}_{\text{rolling}}$)

The current observation is excluded from the rolling baseline so that the baseline does not directly contain the observation being evaluated.

The model is unsupervised in its fitting procedure. For evaluation, ground-truth labels were available in the synthetic dataset. Two model configurations were tested: a label-informed contamination setting derived from the training distribution and a label-independent fixed 5% contamination setting. A simple $\text{NRW} > 15\%$ rule was also used as a naive baseline. This distinction is important because the label-informed configuration should not be interpreted as a purely deployment-independent result.

### 3.4 IoT and Hardware Integration

The project contains ESP32 gateway firmware implementing Wi-Fi communication, NTP time handling, flow/pressure/consumption inputs, offline buffering, heartbeat reporting, batch HTTP ingestion and device credentials. The firmware was successfully compiled using the ESP32 toolchain. Physical flashing and sensor validation were not performed.

To test the integration without physical hardware, a Python software hardware emulator was implemented. It communicates with the same backend API that the gateway firmware targets. The emulator supports normal operation, leak scenarios, invalid readings, simulated uplink outage, local buffering and recovery.

### 3.5 Security and Access Control

- **JWT-based user authentication** with short-lived access tokens.
- **Argon2 password hashing** and generic login error handling.
- **Role-based access control (RBAC)** for administrator, engineer and viewer roles.
- **Redis-backed login rate limiting** and device throttling.
- **Device API keys** stored as SHA-256 hashes and revocable by administrators.
- **Input, timestamp, unit and plausible-range validation** at ingestion.
- **Audit logging** of relevant security and operational actions.

### 3.6 Containerized and Cloud-Ready Architecture

The system separates web, API, worker, PostgreSQL and Redis services and provides a production-oriented Docker Compose configuration with NGINX. This structure makes the application suitable for deployment to a cloud virtual machine or container platform. However, the submitted prototype was verified primarily in a local Docker environment; a public AWS/Azure/GCP deployment was not performed. Therefore, this paper uses the term 'cloud-ready' rather than claiming cloud deployment.

---

## 4. Implementation

The implementation stack across all operational tiers is summarized in Table 1.

**Table 1: Implemented Technology Stack and Functional Purpose**

| Layer | Implemented Technology | Functional Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 16, React 18, TypeScript, Recharts, Tailwind CSS | Dashboard, authentication and operational views |
| **API** | Python 3.12+, FastAPI, async SQLAlchemy | Business logic, authentication, readings and workflows |
| **Database** | PostgreSQL 16, Alembic | Persistent water, NRW, AI, device and maintenance data |
| **Coordination** | Redis 7 | Rate limiting, throttling and worker coordination |
| **Worker** | Python background worker | Periodic NRW calculation, AI processing and alert creation |
| **AI** | scikit-learn Isolation Forest | Anomaly scoring and feature evaluation |
| **IoT** | ESP32 C++ firmware + Python emulator | Gateway/device integration and failure simulation |
| **Deployment** | Docker Compose + NGINX | Containerized deployment configuration and reverse proxy |

### 4.1 Operational Workflow

The integrated runtime execution sequence comprises nine distinct stages:
1. A device or software emulator submits a batch of readings via HTTP `POST /api/v1/readings/batch`.
2. The API authenticates the device key and validates the submitted measurements against operating range limits.
3. Accepted readings are persisted in PostgreSQL with source tagging and idempotency tracking.
4. The background worker identifies zones with sufficient new data.
5. The NRW engine calculates input volume via trapezoidal integration, consumption difference and NRW percentage.
6. The AI engine computes an anomaly score from the four engineered features.
7. When configured severity conditions are met, an alert is automatically created.
8. The maintenance workflow links operational work to the alert and tracks acknowledgement and resolution.
9. The dashboard exposes the current zone, alert, maintenance and system information to authorized users.

---

## 5. Dataset and Experimental Setup

The AI experiment uses a synthetic dataset containing 10,800 rows representing 60 zones over 180 days. The data are divided by zone rather than by random individual rows: 42 zones are used for training and 18 zones are held out for testing. This setup is intended to reduce leakage of zone-specific patterns between training and evaluation.

**Table 2: Dataset Characteristics and Experimental Configuration**

| Parameter / Item | Specification / Value |
| :--- | :--- |
| **Total synthetic records** | 10,800 daily records |
| **Number of zones** | 60 synthetic district metering areas |
| **Duration represented** | 180 days |
| **Training zones** | 42 zones (7,560 rows) |
| **Held-out test zones** | 18 zones (3,240 rows) |
| **Model** | Isolation Forest (`n_estimators=100`, `random_state=42`) |
| **Engineered features** | 4 (NRW %, Night-flow ratio, Pressure, NRW deviation from rolling) |
| **Baseline for comparison** | Naive threshold rule ($\text{NRW} > 15\%$) |

### 5.1 AI Evaluation Results

The performance of the two Isolation Forest contamination regimes alongside the domain baseline is summarized in Table 3.

**Table 3: Anomaly Detection Performance Comparison on Held-Out Test Zones**

| Configuration | Precision | Recall | F1 Score | Interpretation / Key Takeaway |
| :--- | :---: | :---: | :---: | :--- |
| **Label-informed contamination** ($\gamma = 0.0868$) | 0.9238 | 0.9238 | **0.9238** | Strong synthetic held-out result; contamination uses training label prevalence. |
| **Fixed 5% contamination** ($\gamma = 0.0500$) | **0.9922** | 0.5695 | 0.7236 | Deployment-independent configuration; high precision but lower recall. |
| **NRW > 15% baseline rule** | 0.6677 | **0.9910** | 0.7978 | Simple heuristic; high recall but high false positive rate (FP = 110). |

The results do not support a claim of 92.38% real-world leak-detection accuracy. The label-informed configuration is useful for demonstrating the model's behavior under the synthetic evaluation design, but the fixed 5% configuration performs below the simple threshold baseline on F1. This finding is retained rather than hidden because it provides a more realistic view of the current model's limitations.

---

## 6. Software and Integration Verification

The prototype was subjected to rigorous multi-tier verification covering automated backend tests, syntax compilation, container parsing, API contract checks, and hardware emulation scenarios.

**Table 4: Comprehensive Verification Matrix**

| Verification Item | Observed Result | Status |
| :--- | :--- | :---: |
| **Backend automated tests** | 94/94 passed against dedicated PostgreSQL test DB and Redis test DB | **PASS** |
| **Python syntax compilation** | Backend, worker, ML, and hardware-emulator Python files compiled successfully | **PASS** |
| **Docker Compose configuration** | Compose YAML configurations parsed successfully | **PASS** |
| **Device/emulator ingestion** | HTTP 201 responses from actual API endpoint (`/readings/batch`) | **PASS** |
| **Valid emulator readings** | 24 valid readings accepted during verified test execution | **PASS** |
| **Invalid reading handling** | 1 deliberately invalid reading rejected with validation error | **PASS** |
| **Heartbeat reporting** | Successful heartbeat responses updating device online timestamp | **PASS** |
| **Outage buffering & recovery** | 6 readings buffered locally during uplink outage and successfully flushed | **PASS** |
| **ESP32 firmware** | Compiled cleanly against ESP32 toolchain | **PASS (Compile only)** |
| **Physical sensor validation** | No physical board/sensor execution performed | **NOT TESTED** |
| **Public cloud deployment** | Not deployed to AWS, Azure, or GCP | **NOT TESTED** |
| **Large-scale load testing** | Not performed at utility scale | **NOT TESTED** |

### 6.1 Hardware Emulator Verification

A verified emulator run used a leak scenario with eight cycles, a two-cycle simulated uplink outage and an injected invalid reading. Cycles 1, 2, 5, 7 and 8 successfully submitted valid readings. During the simulated outage, readings were buffered locally and then flushed after connectivity was restored. At cycle 6, two readings were accepted and one deliberately invalid flow reading was rejected because its normalized value exceeded the configured plausible range. This demonstrates software-level integration with the actual backend API; it does not demonstrate physical sensor accuracy.

---

## 7. Discussion

The main strength of SmartNRW is the integration of measurement, analytics and operational workflow in one prototype. The deterministic NRW calculation provides an interpretable accounting layer, while the anomaly detector adds a data-driven signal that can be used for prioritization. The alert-to-maintenance relationship makes the system operationally meaningful beyond a simple analytics dashboard.

The evaluation also demonstrates why careful reporting is necessary. A strong F1 value under a label-informed synthetic configuration does not automatically imply field performance. The fixed 5% configuration underperformed the simple NRW threshold baseline in F1, showing that model configuration and data characteristics materially affect usefulness. Real deployments would require representative utility data, sensor calibration, hydraulic context, seasonal behavior and field validation.

The architecture addresses security and maintainability at a prototype level through authentication, RBAC, validation, rate limiting, audit logging and separated services. However, the current system should not be described as a fully production-validated utility platform. Public-cloud deployment, TLS termination, enterprise secret management, automated backup/restore, large-scale load testing and physical sensor validation remain deployment-specific work.

---

## 8. Alignment with SDG 9

The project is aligned with the innovation and infrastructure themes of **Sustainable Development Goal 9 (Industry, Innovation and Infrastructure)**, particularly the emphasis on reliable, sustainable and resilient infrastructure and the adoption of technology and innovation [8]. The relationship is indirect and project-level: SmartNRW applies digital data collection, software infrastructure, machine learning and IoT integration to a water-infrastructure management problem. The project should not claim that the prototype itself measures SDG 9 indicators or proves impact at a city or national scale.

---

## 9. Limitations

- **Synthetic AI Dataset:** The AI dataset is synthetic; no municipal or field-collected NRW dataset was used for model evaluation.
- **Model Generalizability:** AI results therefore demonstrate prototype behavior under the stated experimental setup rather than real-world leak-detection accuracy.
- **Firmware Execution:** The ESP32 firmware was compiled but not flashed and tested on physical hardware.
- **Hardware Emulation vs. Physical Calibration:** The software hardware emulator is not equivalent to physical sensor calibration or field-network validation.
- **Deployment Scope:** The architecture is cloud-ready and containerized, but no public AWS, Azure or GCP deployment was performed.
- **Scalability Testing:** Large-scale performance and horizontal scaling were not experimentally demonstrated with load tests.
- **Session Management:** The current authentication design uses browser-side token storage and does not include a full production identity-management stack.
- **Production Hardening:** Production TLS, enterprise secret management, automated backup/restore and independent penetration testing were outside the demonstrated scope.

---

## 10. Future Work

- **Empirical Field Data:** Collect representative real-world flow, pressure and consumption data from a municipal water distribution network.
- **Physical Sensor Calibration:** Calibrate and validate physical flow and pressure sensors connected to the ESP32 gateway.
- **Cloud Infrastructure Deployment:** Deploy the containerized system on a public cloud environment (AWS/GCP/Azure) and measure resource usage, latency, and availability.
- **Utility-Scale Load Testing:** Perform load testing with realistic device fleets (hundreds of gateways) and high-frequency reading volumes.
- **Advanced Anomaly Models & XAI:** Evaluate additional anomaly-detection methods (e.g., autoencoders, graph neural networks) and explainability techniques (SHAP) using field data.
- **Hardened Security Controls:** Add stronger production security controls such as HTTPS/TLS termination, managed cloud secrets, and httpOnly cookie-based session handling.
- **GIS and Hydraulic Integration:** Integrate hydraulic-network context (EPANET models) and spatial/GIS information for pinpoint localization and operational decision support.

---

## 11. Conclusion

SmartNRW demonstrates an end-to-end digital approach to NRW monitoring by combining validated data ingestion, deterministic NRW accounting, machine-learning anomaly detection, automated alerts, maintenance workflow and dashboard visualization. The prototype includes a secure device-ingestion path and a software hardware emulator that communicates with the actual backend. Automated verification achieved 94/94 passing backend tests on the dedicated test environment, and the emulator successfully demonstrated valid ingestion, heartbeat, outage buffering/recovery and invalid-data rejection.

The AI evaluation provides a controlled demonstration rather than field validation. The label-informed configuration achieved an F1 score of 0.9238 on synthetic zone-held-out data, whereas the fixed 5% configuration achieved 0.7236 compared with 0.7978 for the simple NRW-threshold baseline. These results motivate further evaluation with representative real-world water-network data. Overall, the project provides a substantive BTech-level prototype and a cloud-ready architecture while explicitly distinguishing implemented and verified capabilities from future deployment work.

---

## 12. Project Status and Claim Boundaries

This paper intentionally uses conservative terminology:
- **'Implemented'** refers to functionality present in the submitted codebase.
- **'Verified'** refers to a test or demonstration actually performed.
- **'Cloud-ready'** refers to containerized deployment architecture and does not mean public-cloud deployment.
- **'AI anomaly detection'** refers to statistical anomaly scoring and does not mean a confirmed physical leak diagnosis.
- **'IoT integration'** refers to the implemented device API, emulator and compiled ESP32 firmware; physical sensor validation is not claimed.

---

## References

1. **B. Kingdom, G. Soppe, and J. Sy**, “What is non-revenue water? How can we reduce it for better water service?”, *World Bank Water Blog*, 2016.
2. **World Bank**, “Non-revenue water” discussion in water-sector technical documentation: NRW includes physical and commercial losses and is commonly expressed as a share of supplied water.
3. **B. Z. Rousso, M. Lambert, and J. Gong**, “Smart water networks: A systematic review of applications using high-frequency pressure and acoustic sensors in real water distribution systems,” *Journal of Cleaner Production*, vol. 410, 2023, Art. 137193.
4. **M. N. Kanyama, F. Bhunu Shava, A. M. Gamundani, and B. Hartmann**, “Machine learning applications for anomaly detection in Smart Water Metering Networks: A systematic review,” *Physics and Chemistry of the Earth, Parts A/B/C*, vol. 134, 2024, Art. 103558.
5. “Cloud Based Machine Learning Approaches for Leakage Assessment and Management in Smart Water Networks,” *Procedia Engineering*, vol. 119, 2015, pp. 43–52.
6. **M. Singh and S. Ahmed**, “IoT based smart water management systems: A systematic review,” *Materials Today: Proceedings*, vol. 46, Part 11, 2021, pp. 5211–5218.
7. **F. T. Liu, K. M. Ting, and Z.-H. Zhou**, “Isolation-based anomaly detection,” *ACM Transactions on Knowledge Discovery from Data*, vol. 6, no. 1, 2012.
8. **United Nations Department of Economic and Social Affairs**, “Goal 9: Industry, Innovation and Infrastructure,” *Sustainable Development Goals*, official UN SDG portal.

---

## Appendix A — Evidence Notes for Review-2

The numerical implementation and verification statements in this draft are based on the current SmartNRW project status supplied during development and review. The paper deliberately avoids unsupported claims such as public-cloud deployment, physical sensor validation, real-world AI accuracy, or proven utility-scale scalability:
- **Current automated backend verification:** 94/94 tests passed using the dedicated PostgreSQL test database and Redis test database.
- **Verified software hardware emulator run:** 24 valid readings accepted and 1 deliberately invalid reading rejected; heartbeat and outage buffering/recovery were demonstrated.
- **ESP32 gateway firmware:** successfully compiled using the actual ESP32 toolchain; physical execution was not performed.
- **AI dataset:** synthetic, 10,800 records, 60 zones, 180 days; 42 training zones and 18 held-out zones.
- **AI F1 values reported:** 0.9238 label-informed, 0.7236 fixed 5%, and 0.7978 NRW >15% baseline.

---

## Appendix B — Recommended Review-2 Explanation

> “SmartNRW is an end-to-end digital NRW monitoring prototype. It receives flow, pressure and consumption data through an authenticated API, validates and stores the readings, calculates NRW using time-based flow integration, applies an Isolation Forest anomaly detector, generates alerts and connects alerts to maintenance and resolution. The ESP32 gateway firmware was compiled successfully, and because physical sensor hardware was not available, a software hardware emulator was used to test the actual API integration. The AI evaluation is based on synthetic zone-held-out data, so we do not claim field-validated leak-detection accuracy. The deployment architecture is containerized and cloud-ready, but it was not deployed to a public cloud for this review.”
