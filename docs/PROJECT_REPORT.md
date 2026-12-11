# University Project Report
## PhishGuard AI – Cloud-Native Intelligent Phishing Detection and Threat Analysis System
**Course:** Cloud Product and Platform Engineering (`21IPE315P`)  
**Dataset:** UCI PhiUSIIL Phishing URL Dataset (`ID: 967`, `CC BY 4.0`)

---

## Chapter 1 – Introduction
Phishing remains one of the most prevalent initial-access vectors for credential theft, financial fraud, and enterprise compromise. Attackers continuously register lookalike domains, abuse URL shorteners, embed raw IP literals, or hide deceptive paths behind HTTPS certificates.

**PhishGuard AI** is a cloud-native, explainable URL threat-analysis web platform built across all five units of **Cloud Product and Platform Engineering (`21IPE315P`)**. Unlike naive security tools that crawl suspicious links at runtime, PhishGuard AI performs **purely static lexical and structural URL analysis**—never visiting, downloading, or executing target webpages. It combines reproducible ETL (`Pandas`, `Apache Parquet`, `PySpark`/`SparkSQL`), 5-model machine learning benchmarking (`Scikit-learn`, `XGBoost`), experiment governance (`MLflow`), local explainability (`SHAP` + independent security heuristics), anonymized dimensional telemetry (`SQLite` Star Schema), automated CI/CD (`Pytest`, `Ruff`, `Bandit`, `Jenkins`), local containerization (`Docker`), and `Hugging Face Spaces` (`Gradio` SDK / `ZeroGPU`).

---

## Chapter 2 – Literature Survey / Existing System
Traditional phishing detection systems rely on three paradigms:
1. **Blocklists & Signature Feeds:** Services such as static URL blocklists offer low false positives for known threats but fail against newly registered zero-hour phishing domains.
2. **Dynamic Webpage / DOM Crawlers:** Frameworks like the original PhiUSIIL paper (Prasad & Chandra, 2023) extract HTML tag counts, copyright indicators, and title-similarity indices from webpage source code. While highly accurate in offline benchmarks, fetching live pages during inference introduces SSRF, drive-by malware, and latency risks unless heavily sandboxed.
3. **Lexical URL Machine Learning:** Extracting pure string, structural, and entropy features from the URL itself enables sub-millisecond, zero-crawl classification on CPU-only infrastructure.

**Gap Addressed by PhishGuard AI:** Many academic ML prototypes either leak HTML features from datasets into inference (causing train-serving skew), split URLs randomly across identical domains (causing data leakage), omit probability calibration, or store raw user URLs containing sensitive query tokens. PhishGuard AI resolves all four gaps cleanly.

---

## Chapter 3 – Requirement Analysis
### 3.1 Hardware & Cost Constraints
- Primary development environment: Windows laptop (16 GB RAM, CPU-only), compatible with macOS M1 (8 GB unified memory) and free-tier Hugging Face Spaces.
- Zero dedicated GPUs, zero mandatory paid APIs, and zero Kubernetes/microservice overengineering.

### 3.2 Functional Requirements
- Single-URL scanner returning predicted class, ML probability, independent heuristic score, risk tier (`Low`/`Medium`/`High`), SHAP contributions, rule observations, and defensive recommendations.
- Batch CSV analyzer with size/row caps, summary Plotly charts, and formula-sanitized CSV download.
- Live analytics dashboard backed by SQLite star schema without storing raw URLs by default.
- Model Performance, Threat Intelligence (`STRIDE` / `OWASP`), and About tabs.

### 3.3 Non-Functional & Security Requirements
- Strict input/CSV validation, non-clickable defanged URLs, parameterized SQLite queries, `.env`-driven configuration, and standalone inference decoupled from MLflow/PySpark/Jenkins servers.

---

## Chapter 4 – System Design
*(Refer to `docs/ARCHITECTURE.md` and `docs/DATABASE_DESIGN.md` for full diagrams and DDL.)*

### 4.1 High-Level Architecture
- **Offline Pipeline:** `src/data_loader.py` -> `src/etl.py` (Parquet + domain-grouped splits) -> `src/spark_etl.py` (SparkSQL EDA) -> `src/train.py` + `src/evaluate.py` (MLflow + `@champion` export).
- **Online Runtime:** `app.py` (Gradio) -> `src/security.py` -> `src/predict.py` -> `src/features.py` + `src/explain.py` + `src/database.py`.

### 4.2 Database & Star Schema Design
- **Fact Table:** `fact_predictions` (grain: single URL scan event, storing SHA-256 `url_hash`, `predicted_label`, `phishing_probability`, `heuristic_risk_score`, `inference_ms`).
- **Dimensions:** `dim_date`, `dim_domain`, `dim_risk`, `dim_model`.
- **ER & Star Schema Diagram:** Defined in `docs/DATABASE_DESIGN.md`.

### 4.3 Security Design (`STRIDE`)
Covered across Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege in `docs/THREAT_MODEL.md`.

---

## Chapter 5 – Project Setup and Configuration
1. **Virtual Environment:** Python `3.14.3` `.venv` with `requirements-dev.txt` (training/dev) and lean `requirements.txt` (Docker/HF runtime).
2. **12-Factor Environment Configuration:** `.env.example` defines `STORE_RAW_URLS=false`, `MAX_URL_LENGTH=2048`, `MAX_BATCH_FILE_SIZE_MB=2`, `MAX_BATCH_ROWS=500`, and `MLFLOW_TRACKING_URI=sqlite:///mlruns.db`.
3. **Jira Scrum Setup:** 3 Epics, 14 Stories, 3 Testing Tasks, and 1 Bug organized across Sprints 1–3 in `jira/backlog.csv` (`jira/JIRA_SETUP.md`).
   - `[SCREENSHOT PLACEHOLDER: Live Jira Scrum Board & Backlog imported from jira/backlog.csv]`
4. **Jenkins CI/CD Setup:** 11-stage `Jenkinsfile` configured with Windows/Unix error propagation, pre-deployment `pip-audit` security gate, credential bindings (`HF_TOKEN`, `HF_SPACE_ID`), and manual approval gate (`docs/JENKINS_SETUP.md`).
   - `[SCREENSHOT PLACEHOLDER: Local Jenkins Pipeline Stage View]`

---

## Chapter 6 – Implementation
### 6.1 Data Engineering & PySpark (`src/data_loader.py`, `src/etl.py`, `src/spark_etl.py`)
- Downloaded official UCI PhiUSIIL zip (`235,795` raw rows, SHA-256 `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`).
- Remapped raw labels (`UCI label=1 -> is_phishing=0`, `UCI label=0 -> is_phishing=1`).
- Removed `8` invalid URLs and `425` duplicates (`0` conflicts, `0` missing), yielding **`235,362`** cleaned rows across **`157,349`** registered domain groups.
- Split via `StratifiedGroupKFold(n_splits=20)` into Train (`164,576`), Val (`35,687`), and Test (`35,099`) with **`0` domain overlap**.
- Local PySpark (`local[*]`) & SparkSQL computed class percentages (`42.71%` phishing / `57.29%` legitimate), URL length percentiles, TLD rates, and protocol breakdown (`26.60%` of HTTPS URLs in dataset are phishing).

### 6.2 Shared URL Feature Engineering (`src/features.py`)
Implemented 27 deterministic stdlib-only lexical/structural features (`url_length`, `hostname_length`, `path_length`, `query_length`, counts of dots/hyphens/underscores/slashes/digits/subdomains/special chars/query params, `has_ip_address`, `is_https`, `suspicious_keyword_count`, `percent_encoding_count`, `has_unusual_encoding`, `has_at_symbol`, `has_punycode`, `has_explicit_port`, `url_entropy`, `hostname_entropy`, `digit_ratio`, `alpha_ratio`, `tld_length`, `is_shortener_domain`, `has_brand_in_subdomain`).

### 6.3 Model Training & MLflow (`src/train.py`, `src/evaluate.py`, `MLproject`)
Trained 5 classifiers (`LogisticRegression`, `DecisionTree`, tuned `RandomForest`, `CalibratedClassifierCV(LinearSVC)`, tuned `XGBoost`), logged metrics/plots/signatures to `sqlite:///mlruns.db`, registered `PhishGuardChampion` `v1` (`@champion`), and exported `models/champion_pipeline.joblib`.
- `[SCREENSHOT PLACEHOLDER: MLflow Experiment Comparison & Model Registry @champion UI]`

### 6.4 Explainability, Security & Gradio UI (`src/explain.py`, `src/security.py`, `app.py`)
Implemented `ModelExplainer` (`shap.TreeExplainer` for tree models), independent rule-based observations, non-clickable URL defanging, CSV formula escaping, and the 6-tab dark-navy Gradio dashboard.
- `[SCREENSHOT PLACEHOLDER: PhishGuard AI Gradio Dashboard, URL Scanner & Batch Analysis UI]`
- `[SCREENSHOT PLACEHOLDER: Hugging Face Spaces Live Deployment Page]`

---

## Chapter 7 – Testing
Testing spans unit tests, ETL/Spark/MLflow integration tests, security input/CSV/privacy tests, and UI handler latency verification (`tests/`). Refer to `docs/TEST_CASES.md` for full case IDs, preconditions, and observed Pytest/Ruff/Bandit outputs.

---

## Chapter 8 – Results and Discussion
### 8.1 Validation Comparison (`n = 35,687`)
| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Brier | Train (s) | Infer (ms/1k) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **DecisionTree (Champion)** | 0.995881 | 0.998828 | 0.991658 | **0.995230** | 0.997773 | 0.003902 | 0.6397 | 0.2975 |
| **RandomForest (Tuned)** | 0.995825 | 0.999283 | 0.991075 | 0.995162 | 0.998252 | 0.004553 | 47.8679 | 3.2604 |
| **XGBoost (Tuned)** | 0.995713 | 0.998632 | 0.991463 | 0.995035 | **0.998483** | **0.003786** | 28.5191 | 2.1041 |
| **LogisticRegression** | 0.994256 | 0.999607 | 0.987131 | 0.993330 | 0.997181 | 0.005297 | 0.7006 | 0.3424 |
| **LinearSVM_Calibrated** | 0.993415 | 0.998625 | 0.986161 | 0.992353 | 0.996816 | 0.005828 | 9.2709 | 0.7520 |

### 8.2 Untouched Test Set Results (`DecisionTree`, `n = 35,099`)
- **Accuracy:** `0.995954` | **Precision:** `0.998849` | **Recall:** `0.991595` | **F1-Score:** `0.995209` | **ROC-AUC:** `0.996758` | **Brier Score:** `0.003874`
- **Confusion Matrix:** `TN = 20,210`, `FP = 17`, `FN = 125`, `TP = 14,747` (`FPR = 0.084%`, `FNR = 0.841%`)

### 8.3 Key Discussion, Leakage Audit & External Generalization
While `DecisionTree` won on validation F1/Recall and inference speed (`0.2547 ms/1k` on test), `XGBoost` achieved the best ROC-AUC (`0.998483`) and calibration Brier score (`0.003786`).

A dedicated leakage audit verified **0 exact URL overlap** and **0 domain-group overlap** across Train, Validation, and Test splits, confirming the `99.60%` test accuracy is not caused by data leakage. Instead, analysis of `35,099` test rows revealed a structural collection shortcut in UCI PhiUSIIL: `100%` of `http://` rows (`8,787`) and `100%` of `https://` rows with `num_slashes > 2` (`5,827`) are phishing, whereas `98.74%` of root `https://` rows (`num_slashes <= 2`, `20,485`) are legitimate.

When evaluated **without retraining** on an independent external dataset (`DatasetWebFraudDetection`, `9,043` non-overlapping URLs where legitimate URLs average `3.80` slashes and `47.35%` HTTPS), the champion achieved **`99.07%` phishing recall** (`TP=4,879, FN=46`) but `54.22%` accuracy (`FPR=0.9942`, `ROC-AUC=0.4980`) due to covariate shift on legitimate deep-path/HTTP URLs. This finding is transparently documented in the application and future-work roadmap.

---

## Chapter 9 – Challenges Faced
1. **Python 3.14 & PySpark Compatibility:** Building `pyspark` cleanly on Windows without native Hadoop `winutils.exe` required implementing a Pandas-to-Spark fallback in `src/spark_etl.py` so SparkSQL analytics run reliably across Windows, macOS, and Linux.
2. **MLflow 3.x `skops` Serialization Restriction:** `mlflow.sklearn.log_model` defaulted to `skops`, rejecting `sklearn.tree._tree.Tree` as an untrusted type. Resolved by explicitly configuring `serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_CLOUDPICKLE` for trusted local model artifacts.
3. **Train–Inference Leakage Risk:** Raw PhiUSIIL columns include webpage HTML features unavailable without live crawling. Resolved by dropping all webpage columns and recomputing 27 static URL features in `src/features.py`, combined with `StratifiedGroupKFold` by registered domain.

---

## Chapter 10 – Conclusion
PhishGuard AI successfully demonstrates an end-to-end, CPU-efficient, security-first phishing URL detection platform satisfying all five CPPE (`21IPE315P`) syllabus units. By unifying reproducible ETL, SparkSQL EDA, MLflow governance, SHAP explainability, SQLite star-schema analytics, and DevSecOps automation, the system delivers both academic rigor and practical engineering quality.

---

## Chapter 11 – Future Enhancements
1. Incorporate external curated legitimate deep-path URL datasets (e.g., Tranco deep links) to reduce `http://` / path-depth sampling bias.
2. Add optional passive DNS / WHOIS domain-age enrichment behind explicit opt-in sandboxing.
3. Optional cloud extensions: export `fact_predictions` aggregates to Google BigQuery Sandbox and visualize operational telemetry in Grafana.
4. Add lightweight RAG-based cybersecurity awareness assistant once core services are deployed.

---

## Chapter 12 – References
1. Prasad, A., & Chandra, S. (2023). *PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning*. Computers & Security, 103545. `https://doi.org/10.1016/j.cose.2023.103545`
2. UCI Machine Learning Repository – PhiUSIIL Phishing URL (Website) Dataset (ID 967): `https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset`
3. OWASP Top 10 Web Application Security Risks: `https://owasp.org/www-project-top-ten/`
4. Microsoft STRIDE Threat Modeling Framework.
5. MLflow Documentation, Scikit-learn Documentation, XGBoost Documentation, SHAP Documentation, Apache Spark SQL Guide, Gradio Documentation.

---

## Chapter 13 – Appendices
- **Appendix A:** `jira/backlog.csv`, `jira/SPRINT_PLAN.md`, `jira/JIRA_SETUP.md`
- **Appendix B:** `docs/DATASET.md`, `docs/DATABASE_DESIGN.md`, `docs/THREAT_MODEL.md`
- **Appendix C:** `docs/MLFLOW_GUIDE.md`, `docs/JENKINS_SETUP.md`, `docs/DEPLOYMENT.md`
- **Appendix D:** `docs/SYLLABUS_MAPPING.md`, `docs/TEST_CASES.md`, `docs/RESULTS.md`, `docs/DEMO_SCRIPT.md`
