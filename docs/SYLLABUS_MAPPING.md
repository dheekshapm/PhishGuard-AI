# CPPE (`21IPE315P`) Syllabus Mapping – PhishGuard AI

This document maps all five units of **Cloud Product and Platform Engineering (`21IPE315P`)** directly to implemented components and explicitly distinguishes **Implemented**, **Partially Implemented**, and **Unimplemented** topics.

| Unit | Syllabus Topic | Status | Implementation Evidence in PhishGuard AI |
| :--- | :--- | :--- | :--- |
| **Unit 1: Cloud Product Engineering** | Product lifecycle & PRD | **Implemented** | `docs/PRD.md`, 5-phase delivery plan |
| | Agile, Scrum & Jira | **Implemented** | `jira/backlog.csv`, `jira/SPRINT_PLAN.md`, `jira/JIRA_SETUP.md` (3 Sprints, 3 Epics, DoD) |
| | 12-Factor App principles | **Implemented** | `.env.example`, `src/config.py`, stateless predictor, explicit `requirements.txt`, port binding (`7860`) |
| | GitHub & version control | **Implemented** | `.gitignore`, `.github/PULL_REQUEST_TEMPLATE.md`, branching & commit conventions in `README.md` |
| | Docker containerization | **Implemented** | `Dockerfile` (non-root `appuser`, healthcheck), `.dockerignore` |
| | Jenkins CI/CD & automated testing | **Implemented** | 11-stage `Jenkinsfile` (with pre-deploy `pip-audit` gate), `tests/` Pytest unit & integration suite, `docs/JENKINS_SETUP.md` |
| **Unit 2: Data Engineering Fundamentals** | Python, Pandas & DataFrames | **Implemented** | `src/data_loader.py`, `src/etl.py`, `src/features.py` |
| | Apache Parquet columnar storage | **Implemented** | `data/processed/{cleaned_urls,train,val,test}.parquet` |
| | PySpark & SparkSQL | **Implemented** | `src/spark_etl.py` (`SparkSession`, DataFrames, SparkSQL views & aggregations) |
| | Scikit-learn & XGBoost pipelines | **Implemented** | `src/train.py` (5 classifiers, `Pipeline`, `RandomizedSearchCV`, `CalibratedClassifierCV`) |
| | MLflow tracking & Model Registry | **Implemented** | `mlruns.db`, `MLproject`, `@champion` alias, `docs/MLFLOW_GUIDE.md` |
| **Unit 3: Modern Data Architectures** | Data ingestion & storage | **Implemented** | UCI PhiUSIIL zip ingestion -> Parquet + SQLite |
| | ER diagrams & normalization | **Implemented** | Normalized dimension & fact tables in `src/database.py` & `docs/DATABASE_DESIGN.md` |
| | Star schema & dimensional modelling | **Implemented** | `fact_predictions` + `dim_date`, `dim_domain`, `dim_risk`, `dim_model` |
| | Data visualization | **Implemented** | Plotly interactive charts & Matplotlib evaluation plots in `app.py` & `assets/` |
| | Google BigQuery Sandbox | **Unimplemented** | Listed as an optional extension; omitted to avoid mandatory cloud account/billing setup |
| | Grafana monitoring | **Unimplemented** | Listed as an optional extension; core analytics served natively via Gradio + Plotly + SQLite |
| **Unit 4: AI Engineering** | Python & NumPy statistics | **Implemented** | Shannon entropy, character ratios, SparkSQL percentiles, Brier score |
| | Exploratory Data Analysis (EDA) | **Implemented** | Validation report + PySpark EDA (`protocol_stats`, `url_length_stats`, `top_tlds`) |
| | Classification: LR, DT, RF, SVM, XGBoost | **Implemented** | All 5 models trained and compared on domain-grouped splits in `src/train.py` |
| | Hyperparameter tuning & Explainability | **Implemented** | `RandomizedSearchCV` (RF, XGBoost), SHAP `TreeExplainer` + rule explanations (`src/explain.py`) |
| | Reinforcement Learning / Generative AI | **Unimplemented** | Not applicable to supervised tabular URL classification; RAG assistant marked optional & not implemented |
| **Unit 5: Embedded Systems Security & Threat Mitigation** | Input validation & secure software architecture | **Implemented** | `src/security.py` (URL syntax/scheme/length validation, CSV size/row/formula checks, zero-crawl) |
| | Spoofing & information disclosure defense | **Implemented** | SHA-256 `url_hash`, `STORE_RAW_URLS=false`, HTML defanging, punycode/brand subdomain features |
| | STRIDE threat modeling & OWASP review | **Implemented** | `docs/THREAT_MODEL.md`, Threat Intelligence tab in `app.py`, `bandit` & `pip-audit` |
| | Access control & secret management | **Partially Implemented** | Jenkins credential bindings & `.env` secret isolation implemented; free HF Space lacks end-user login auth |
| | Embedded hardware testing / low-level cryptography | **Unimplemented** | Cloud-native software system (no embedded microcontroller hardware or custom cryptography implemented) |
