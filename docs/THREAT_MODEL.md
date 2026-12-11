# Security Architecture & STRIDE Threat Model – PhishGuard AI

## 1. Security Scope & Defensive Posture
PhishGuard AI is an educational defensive URL analysis prototype (CPPE Unit 5). It deliberately **never** implements:
- Phishing webpage generation or cloning
- Credential collection forms
- Automated crawling, fetching, or execution of target URLs

---

## 2. STRIDE Threat Model Matrix

| STRIDE Category | Potential Threat | Affected Component(s) | Impact | Implemented Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **Spoofing** | Attacker crafts lookalike domains (`paypal.login.xn--p1ai`) or uploads disguised non-CSV files. | URL Scanner, Batch Upload (`src/security.py`, `src/features.py`) | Misleading classification or parser abuse | `has_punycode`, `has_brand_in_subdomain` features; strict `.csv` extension + UTF-8 + `url` column validation. |
| **Tampering** | SQL injection via URL/domain strings; CSV formula injection (`=CMD(...)`) when analysts open exported CSVs in Excel; unverified model/dataset changes. | `src/database.py`, Batch Export (`app.py`), `data/`, `models/` | DB corruption, workstation command execution via Excel, silent model drift | 100% parameterized SQLite queries; `sanitize_dataframe_for_csv()` neutralizes `=`, `+`, `-`, `@`, `\t`, `\r`; SHA-256 dataset versioning logged in MLflow. |
| **Repudiation** | Unaudited predictions or inability to trace which model version produced a score. | `src/database.py`, `src/train.py` | Loss of forensic traceability | `fact_predictions` logs timestamp, `model_key` (MLflow run ID + version), and `url_hash`; MLflow logs all training runs and parameters. |
| **Information Disclosure** | Submitted URLs containing OAuth tokens, reset keys, or PII exposed in public dashboard; HTML/XSS injection via malicious URL payloads; leaked deployment tokens. | Dashboard History (`app.py`), `src/database.py`, GitHub/Jenkins | Token theft, stored XSS, account takeover on HF Space | `STORE_RAW_URLS=false` stores only SHA-256 `url_hash` + `domain_group`; `defang_url()` HTML-escapes and neutralizes links; `.env` gitignored; Jenkins uses credential bindings. |
| **Denial of Service (DoS)** | Huge URL strings (>100 KB), massive CSV uploads, or catastrophic regex backtracking (ReDoS). | `src/security.py`, `src/features.py`, `app.py` | Memory exhaustion / worker freeze | `MAX_URL_LENGTH=2048`, `MAX_BATCH_FILE_SIZE_MB=2`, `MAX_BATCH_ROWS=500`, linear-time regexes (`CONTROL_CHAR_RE`, `PERCENT_ENCODING_RE`). |
| **Elevation of Privilege** | Container breakout or privileged process execution; unsafe `skops`/pickle loading from untrusted artifacts. | `Dockerfile`, `app.py` | Host compromise | Docker runs as non-root `appuser` (UID 1000); only trusted locally trained `champion_pipeline.joblib` packaged in image. |

---

## 3. OWASP Top 10 Alignment Checklist
- **A01 Broken Access Control:** Deployment stage in `Jenkinsfile` gated by manual `input` approval and branch `main` restriction; Hugging Face tokens scoped solely to deployment job.
- **A03 Injection:** Parameterized SQL queries, strict scheme allowlist (`http`, `https` only—blocks `javascript:`, `data:`, `file:`), HTML escaping, and CSV formula prefix escaping.
- **A04 Insecure Design:** Zero-crawl static architecture eliminates SSRF and drive-by malware risk completely.
- **A05 Security Misconfiguration:** Minimal Docker image (`python:3.12-slim`), `.dockerignore` strips tests/raw data/secrets, `.env.example` documents safe defaults.
- **A06 Vulnerable and Outdated Components:** `bandit -r src app.py -ll` and `pip-audit` included in `requirements-dev.txt` and CI checks, enforced by the Stage 10 `Dependency Security Audit Gate` in `Jenkinsfile`.

---

## 4. Residual Limitations
- Free-tier Hugging Face Spaces do not provide built-in user authentication; public Spaces are accessible to anyone with the URL (mitigated by zero raw-URL storage).
- Static lexical analysis cannot inspect post-redirect landing pages, JavaScript obfuscation, or live page DOM content.
- **External Dataset Generalization:** Evaluated without retraining on `9,043` non-overlapping URLs from `DatasetWebFraudDetection` (`4,925` phishing, `4,118` legitimate), the champion achieved `99.07%` phishing recall (`TP=4,879`, `FN=46`) but `54.22%` accuracy (`FPR=0.9942`, `ROC-AUC=0.4980`) due to covariate shift on legitimate deep-path and HTTP URLs.
