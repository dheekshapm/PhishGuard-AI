---
title: PhishGuard AI
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
short_description: Static URL phishing detection with XGBoost/MLflow, SHAP XAI, and SQLite analytics
---

# PhishGuard AI – Cloud-Native Intelligent Phishing Detection & Threat Analysis

**PhishGuard AI** is a CPU-friendly, explainable machine learning web application that classifies URLs as **Legitimate** or **Potential Phishing** using static lexical and structural URL features—without ever visiting, resolving, or executing suspicious websites.

Built for **Cloud Product and Platform Engineering (`21IPE315P`)**.

---

## Key Capabilities
- **Static URL Scanner:** Predicts phishing probability, separates ML model probability from independent rule-based heuristic scores, renders local **SHAP** attributions, and displays non-clickable defanged URLs.
- **Batch CSV Analysis:** Validates uploaded `.csv` files (2 MB / 500 rows max), scores URLs in bulk, visualizes risk tiers, and exports formula-safe CSV reports.
- **Live SQLite Star-Schema Dashboard:** Tracks total scans, risk distribution, daily trends, and anonymized history (SHA-256 hashes + domain groups; raw URLs are **not stored** by default).
- **Reproducible Data & ML Pipeline:** Official **UCI PhiUSIIL** dataset (`CC BY 4.0`), domain-grouped 70/15/15 splits in **Apache Parquet**, **PySpark & SparkSQL** analytics, and 5-model comparison logged in **MLflow** with `@champion` Model Registry governance.
- **DevSecOps Ready:** Pytest unit/integration tests, Ruff linting, Bandit security checks, 10-stage `Jenkinsfile`, and non-root `Dockerfile`.

---

## Project Structure
```text
PhishGuard-AI/
├── app.py                  # Gradio enterprise dashboard (standalone inference)
├── MLproject               # MLflow Project entrypoints
├── Dockerfile              # CPU-only non-root container
├── Jenkinsfile             # 10-stage CI/CD pipeline
├── requirements.txt        # Lean runtime inference dependencies
├── requirements-dev.txt    # Full dev, training, PySpark, MLflow & test deps
├── src/                    # Core config, ETL, PySpark, features, ML, XAI, DB, security
├── tests/                  # Pytest unit, integration, security, and DB tests
├── scripts/                # CLI runners for Phase 1 ETL & Phase 2 ML training
├── jira/                   # Jira Scrum CSV backlog, sprint plan & setup guide
└── docs/                   # PRD, architecture, dataset, DB, STRIDE, report & guides
```

---

## Quick Start (Local Development)

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```
*(On macOS/Linux: `source .venv/bin/activate`)*

### 2. Run Data Engineering & ML Training Pipelines (Optional if `models/` already present)
```powershell
python scripts/run_phase1.py
python scripts/run_train.py
```

### 3. Launch MLflow Tracking UI
```powershell
mlflow ui --backend-store-uri sqlite:///mlruns.db --host 127.0.0.1 --port 5000
```

### 4. Launch the Application
```powershell
python app.py
```
Open `http://127.0.0.1:7860` in your browser.

### 5. Run Tests & Security Checks
```powershell
pytest -v
ruff check src app.py tests
bandit -r src app.py -ll
```

---

## Git Branching & Contribution Guidelines
- **Branching Strategy:** `main` (protected release branch), `develop` (integration), `feature/<ticket>-<short-desc>`, `fix/<ticket>-<short-desc>`.
- **Commit Convention (Conventional Commits):** `feat:`, `fix:`, `docs:`, `test:`, `ci:`, `refactor:`, `chore:`.
- **Pull Requests:** Use `.github/PULL_REQUEST_TEMPLATE.md` and verify `pytest`, `ruff`, and `bandit` pass before merging. Never commit `.env`, credentials, virtual environments, or raw datasets.

## License & Dataset Attribution
- Application source code: **MIT License** (see `LICENSE`).
- Primary training dataset: **UCI PhiUSIIL Phishing URL (Website) Dataset** (`CC BY 4.0`) — Prasad, A., & Chandra, S. (2023), *Computers & Security*, `https://doi.org/10.1016/j.cose.2023.103545`.
