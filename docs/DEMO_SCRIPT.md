# PhishGuard AI – Live Demonstration & Viva Script

**Duration:** ~8–10 minutes (Academic + Hiring Assessment Walkthrough)

## 1. Introduction & Architecture (1 min)
- Open `README.md` / `docs/ARCHITECTURE.md`.
- Explain the core engineering decision: **Static lexical-only URL analysis** (`src/features.py`) shared identically by offline training and live inference—zero network connections to suspicious URLs, zero MLflow/PySpark overhead in the deployed container.

## 2. Jira Scrum & Agile Governance (1.5 min)
- Show your live Jira Scrum board imported from `jira/backlog.csv` (`3 Epics`, `3 Sprints`, Story Points, Acceptance Criteria, Bug workflow, and Definition of Done).

## 3. Data Engineering & PySpark (1.5 min)
- Present `data/processed/validation_report.json` & `data/processed/spark_analytics.json`.
- Highlight:
  - 235,795 raw UCI PhiUSIIL rows -> 235,362 cleaned rows across 157,349 domain groups.
  - **0 domain overlap** across Train / Validation / Test splits (prevents domain leakage).
  - SparkSQL insight: 26.6% of HTTPS URLs in the dataset are phishing—proving HTTPS alone never guarantees safety.

## 4. MLflow Experiment Tracking & Model Registry (2 min)
- Start MLflow UI:
  ```powershell
  .\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlruns.db --host 127.0.0.1 --port 5000
  ```
- Compare all 5 runs (`LogisticRegression`, `DecisionTree`, `RandomForest`, `LinearSVM_Calibrated`, `XGBoost`), show Confusion Matrix, ROC Curve, Feature Importance, Model Signature, and the `PhishGuardChampion` `@champion` alias.

## 5. Live Gradio Application Walkthrough (2.5 min)
- Start `python app.py` and open `http://127.0.0.1:7860`:
  1. **URL Scanner:** Test `https://www.example.com/account/overview` and `http://192.0.2.45/paypal-login/verify?account=update&id=881`. Point out non-clickable defanged output, separation between ML Probability and Heuristic Score, SHAP chart, and defensive recommendations.
  2. **Batch Analysis:** Click *Download Safe Sample CSV*, upload it, run batch analysis, show charts and sanitized CSV download.
  3. **Dashboard:** Click *Refresh Dashboard Analytics* to show live SQLite star-schema counts and SHA-256 anonymized history.
  4. **Model Performance & Threat Intelligence:** Show actual validation/test charts and STRIDE/OWASP controls.

## 6. Testing, Security & CI/CD (1.5 min)
- Run `pytest -v` and show `Jenkinsfile` (11 stages, including the pre-deploy `pip-audit` gate) and `Dockerfile` (non-root CPU build).
