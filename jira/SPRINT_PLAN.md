# PhishGuard AI – Sprint Planning & Scrum Governance

## 1. Team Structure (Maximum 4 Members)
| Member Role | Primary Responsibilities |
| :--- | :--- |
| **Member 1 – Product Owner & Data Engineer** | Jira backlog, PRD, UCI PhiUSIIL acquisition, ETL pipeline, PySpark & SparkSQL |
| **Member 2 – ML & MLOps Engineer** | Feature engineering, 5-model training/tuning, calibration, MLflow tracking & registry |
| **Member 3 – Frontend & Database Engineer** | Gradio enterprise UI, Plotly analytics, SQLite star schema, SHAP/XAI integration |
| **Member 4 – Security & DevOps Engineer** | Input/CSV validation, STRIDE/OWASP threat model, Pytest, Jenkins, Docker, HF deployment |

---

## 2. Three-Sprint Execution Plan

### Sprint 1: Foundation, Dataset & Data Engineering (26 Story Points)
- **Sprint Goal:** Establish requirements, architecture, verified UCI PhiUSIIL dataset, leakage-free ETL pipeline, shared lexical feature module, and local PySpark analytics.
- **Planned Items:**
  - Author PRD & System Architecture (`3 pts`)
  - Download & Validate UCI PhiUSIIL Dataset (`3 pts`)
  - Implement Reproducible ETL & Domain-Grouped Splits (`5 pts`)
  - Implement Shared Lexical URL Feature Extractor (`5 pts`)
  - Build Local PySpark & SparkSQL Analytics Module (`5 pts`)
  - Bug Fix: Windows PySpark `winutils.exe` fallback (`2 pts`)
  - Testing Task: Sprint 1 Unit & ETL Tests (`3 pts`)

### Sprint 2: Machine Learning, MLflow, XAI & Application UI (29 Story Points)
- **Sprint Goal:** Train and compare 5 CPU-friendly models in MLflow, register the `@champion` model, implement SHAP + rule-based explainability, and deliver the 6-tab Gradio dashboard.
- **Planned Items:**
  - Train & Compare 5 Classification Models (`8 pts`)
  - Integrate MLflow Tracking & Model Registry (`5 pts`)
  - Implement SHAP & Rule-Based Explainability (`5 pts`)
  - Build Enterprise Gradio Cybersecurity Dashboard (`8 pts`)
  - Testing Task: ML Training & Inference Verification Tests (`3 pts`)

### Sprint 3: Security, Testing, CI/CD, Containerization & Report (28 Story Points)
- **Sprint Goal:** Harden application security, finalize SQLite star schema, automate Jenkins CI/CD & Docker build, verify all tests, and complete the 13-chapter project report.
- **Planned Items:**
  - Implement SQLite Star Schema & Privacy Controls (`5 pts`)
  - Implement Defensive Security & STRIDE Threat Model (`5 pts`)
  - Configure 10-Stage Jenkins CI/CD Pipeline (`5 pts`)
  - Containerize with Docker & Prepare Hugging Face Space (`5 pts`)
  - Testing Task: Full Pytest, Ruff & Bandit Verification (`3 pts`)
  - Complete University Project Report & Demo Script (`5 pts`)

---

## 3. Bug Tracking Workflow
1. **New / Reported:** Tester or developer logs defect with reproduction steps, environment, and severity (`Blocker`, `High`, `Medium`, `Low`).
2. **Triaged:** Product Owner assigns severity and target sprint.
3. **In Progress:** Assigned engineer writes a failing regression test before patching.
4. **In Review:** Pull Request opened using `.github/PULL_REQUEST_TEMPLATE.md`; peer reviews code and `pytest` / `ruff` / `bandit` outputs.
5. **Verified / Done:** Regression test passes in CI and fix is merged.

---

## 4. Definition of Done (DoD)
A story or task is considered **Done** only when:
- Code is committed on a feature branch and merged via Pull Request.
- No hardcoded secrets, raw sensitive URLs, or unused large artifacts are committed.
- Unit and integration tests in `tests/` pass via `pytest`.
- Static code quality (`ruff`) and security (`bandit`) checks pass without critical issues.
- Relevant documentation (`docs/`) and validation/evaluation reports reflect actual observed behavior.
