# System Architecture – PhishGuard AI

## 1. Architectural Principles
PhishGuard AI is engineered around four practical principles tailored for academic clarity (`21IPE315P`) and production readiness:
1. **Zero-Crawl Static Analysis:** URLs are analyzed strictly as strings using Python standard libraries (`urllib.parse`, `ipaddress`, `math`, `re`). No DNS lookup, HTTP fetch, or headless browser is ever executed.
2. **Training–Inference Feature Parity:** [`src/features.py`](../src/features.py) is the single source of truth for all 27 lexical/structural features across ETL, model training, batch scoring, and single-URL scanning.
3. **Decoupled Offline Training vs. Lean Runtime Inference:** Heavy tools (`PySpark`, `MLflow`, `PyArrow`, `pytest`) run only during offline pipelines and CI. The deployed Gradio service (`app.py`) loads `models/champion_pipeline.joblib` directly with minimal dependencies (`requirements.txt`).
4. **12-Factor Configuration & Privacy-by-Design:** Settings come from `.env` / environment variables (`src/config.py`), secrets are never committed, and raw URLs are hashed (SHA-256) before SQLite persistence.

---

## 2. Layered System Architecture

```mermaid
flowchart TB
    subgraph Offline["Offline Data & ML Engineering Pipeline"]
        UCI["UCI PhiUSIIL Dataset (ID 967, CC BY 4.0)"] --> DL["src/data_loader.py"]
        DL --> ETL["src/etl.py (Clean, Dedup, Domain-Grouped 70/15/15 Split)"]
        ETL --> FE["src/features.py (27 Lexical URL Features)"]
        FE --> PQ["Apache Parquet (train/val/test)"]
        PQ --> SPK["src/spark_etl.py (Local PySpark & SparkSQL)"]
        PQ --> TRN["src/train.py + src/evaluate.py (5 Models + Tuning + Calibration)"]
        TRN --> MLF["MLflow Tracking & Registry (sqlite:///mlruns.db, @champion)"]
        TRN --> EXP["Exported Champion Bundle (models/champion_pipeline.joblib)"]
    end

    subgraph Runtime["Cloud-Native Inference & Analytics Application"]
        USR["End User / SOC Analyst (Browser)"] --> UI["app.py (Gradio 6-Tab Enterprise Dashboard)"]
        UI --> SEC["src/security.py (URL & CSV Validation, Defanging, Sanitization)"]
        SEC --> PRD["src/predict.py (Cached Champion Predictor)"]
        PRD --> FE
        PRD --> XAI["src/explain.py (SHAP + Rule Observations + Recommendations)"]
        PRD --> DB["src/database.py (SQLite Star Schema: fact_predictions & dims)"]
    end

    EXP -.-> PRD
```

---

## 3. Component Responsibilities
| Component | Module(s) | Responsibility |
| :--- | :--- | :--- |
| **Configuration** | `src/config.py` | Paths, limits, feature schema, risk thresholds, environment overrides |
| **Ingestion & ETL** | `src/data_loader.py`, `src/etl.py` | Official UCI fetch, SHA-256 versioning, cleaning, conflict removal, leakage-free domain splits |
| **Distributed Analytics** | `src/spark_etl.py` | Local SparkSQL class, length, protocol, TLD, and IP-host aggregations |
| **Feature Store Logic** | `src/features.py` | 27 deterministic lexical/structural URL features |
| **ML & MLOps** | `src/train.py`, `src/evaluate.py`, `MLproject` | 5-model training, RandomizedSearchCV, Brier calibration, MLflow logging & registry |
| **Explainability** | `src/explain.py` | Local SHAP values (`TreeExplainer`) + separate rule-based observations |
| **Security Guardrails** | `src/security.py` | URL syntax/scheme/length validation, CSV size/row/formula guards, defanging |
| **Analytical DB** | `src/database.py` | Normalized star schema in SQLite with anonymized SHA-256 logging |
| **Presentation Layer** | `app.py`, `src/ui_helpers.py` | Dark-navy enterprise Gradio dashboard and Plotly visualizations |
