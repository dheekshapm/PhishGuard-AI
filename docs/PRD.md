# Product Requirements Document (PRD) – PhishGuard AI

## 1. Product Vision
**PhishGuard AI** is a cloud-native, explainable URL threat-analysis web application designed for cybersecurity awareness, academic evaluation (`21IPE315P` – Cloud Product and Platform Engineering), and practical enterprise phishing triage. It analyzes URL strings statically without visiting, downloading, or executing content from suspicious websites.

## 2. Target Users & Personas
- **SOC / Security Analyst:** Needs rapid triage of suspicious URLs from email/chat reports, calibrated phishing probabilities, SHAP explanations, and bulk CSV analysis.
- **General End User / Student:** Needs a clear Low/Medium/High risk indicator, non-clickable defanged URL display, and actionable safety guidance before clicking links.
- **ML / Platform Engineer (Evaluator):** Reviews reproducible ETL, PySpark analytics, MLflow experiment comparison, Model Registry governance (`@champion`), CI/CD automation, Docker packaging, and security posture.

## 3. Functional Requirements
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| FR-01 | Classify single URLs into Phishing vs. Legitimate using static lexical/structural features | Must Have |
| FR-02 | Display ML phishing probability, independent heuristic risk score, and Low/Medium/High risk tier | Must Have |
| FR-03 | Provide global feature importance, local SHAP attributions, and rule-based security observations | Must Have |
| FR-04 | Provide batch CSV upload, schema/size validation, vectorized scoring, charts, and sanitized CSV export | Must Have |
| FR-05 | Render real-time Dashboard analytics from SQLite star schema without storing raw URLs by default | Must Have |
| FR-06 | Compare 5 ML models in MLflow and display actual validation & untouched test metrics in UI | Must Have |
| FR-07 | Provide Threat Intelligence (STRIDE, OWASP, phishing traits) and About Project tabs | Must Have |

## 4. Non-Functional & Security Requirements
- **Zero-Crawl Safety:** Never open HTTP connections, resolve DNS, or render raw clickable URLs from user input or datasets.
- **Hardware Efficiency:** Train and run on CPU-only laptops (Windows 16 GB RAM, macOS M1 8 GB RAM) and free-tier Hugging Face Spaces without GPU or paid APIs.
- **Inference Independence:** Gradio app loads exported `champion_pipeline.joblib` without requiring live MLflow, PySpark, or Jenkins servers.
- **Privacy & Injection Defense:** Store SHA-256 URL hashes and registered domain groups; enforce input length limits, parameterized SQL, HTML defanging, and CSV formula sanitization.
