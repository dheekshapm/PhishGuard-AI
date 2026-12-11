# Test Cases & Verification Matrix – PhishGuard AI

## 1. Automated Unit & Integration Test Cases (`pytest`)

| Test ID | File | Test Name | Scope / Assertion | Status |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | `tests/test_data_loader.py` | `test_compute_file_sha256_deterministic` | Deterministic 64-char SHA-256 dataset versioning hash | PASS |
| TC-02 | `tests/test_data_loader.py` | `test_validate_raw_schema_extracts_counts` | Verifies UCI ID 967, CC BY 4.0, and raw `label=1/0` counts | PASS |
| TC-03 | `tests/test_etl.py` | `test_validate_raw_schema_rejects_missing_columns` | Rejects CSVs missing `URL` or `label` | PASS |
| TC-04 | `tests/test_etl.py` | `test_etl_pipeline_cleans_dedups_and_prevents_domain_leakage` | Cleans missing/invalid URLs, drops conflicts/duplicates, maps `is_phishing`, verifies `0` domain overlap across splits, writes Parquet & SQLite | PASS |
| TC-05 | `tests/test_features.py` | `test_feature_keys_match_schema` | Exact 27-feature schema parity with `FEATURE_COLUMNS` | PASS |
| TC-06 | `tests/test_features.py` | `test_ip_address_and_obfuscation_features` | Detects IP host, explicit port, `@` symbol, `%XX` encoding, suspicious keywords | PASS |
| TC-07 | `tests/test_features.py` | `test_punycode_and_brand_subdomain_detection` | Detects `xn--` punycode and off-domain brand tokens | PASS |
| TC-08 | `tests/test_features.py` | `test_batch_extraction_matches_single` | Batch DataFrame matches single-URL extraction & shortener flag | PASS |
| TC-09 | `tests/test_features.py` | `test_domain_group_extraction` | Extracts registered domain group or IP literal safely | PASS |
| TC-10 | `tests/test_security.py` | `test_validate_url_accepts_valid_http_and_https` | Accepts valid `http://` and `https://` URLs | PASS |
| TC-11 | `tests/test_security.py` | `test_validate_url_rejects_unsafe_and_malformed_inputs` | Rejects empty strings, `javascript:`, `data:`, `file:`, missing scheme, newlines, spaces, >2048 chars | PASS |
| TC-12 | `tests/test_security.py` | `test_defang_and_hash_url` | Defangs `https://` -> `hxxps://` and `.` -> `[.]`, computes SHA-256 | PASS |
| TC-13 | `tests/test_security.py` | `test_csv_formula_sanitization` | Prefixes `=`, `+`, `-`, `@` cells with `'` to block Excel formula injection | PASS |
| TC-14 | `tests/test_security.py` | `test_validate_batch_csv_guards` | Rejects non-`.csv`, missing `url` column, and row counts exceeding limit | PASS |
| TC-15 | `tests/test_spark_etl.py` | `test_spark_analytics_generates_summary` | Verifies SparkSession, SparkSQL aggregations, and `spark_analytics.json` | PASS |
| TC-16 | `tests/test_training_eval.py` | `test_training_and_prediction_end_to_end` | Trains 5 models, registers MLflow champion, tests standalone `PhishGuardPredictor` single & batch inference | PASS |
| TC-17 | `tests/test_database.py` | `test_star_schema_initialization_and_logging` | Verifies star-schema FK inserts, dashboard totals, and `raw_url_redacted IS NULL` privacy guarantee | PASS |
| TC-18 | `tests/test_explain.py` | `test_rule_observations_flag_https_caveat_and_ip_lure` | Verifies HTTPS caveat note, IP/HTTP flags, and recommendations | PASS |
| TC-19 | `tests/test_app_integration.py` | `test_app_handlers_and_latency` | Verifies Gradio single-URL scan, batch CSV export, dashboard refresh, and latency `< 5000 ms` | PASS |

---

## 2. Static Code Quality, Dependency Security & Performance Checks
- **Linting (`ruff check src app.py tests`):** `PASS` (0 errors).
- **Security Scan (`bandit -r src app.py -ll`):** `PASS` (0 Medium/High issues across 3,102 lines scanned).
- **Dependency Compatibility (`pip check`):** `PASS` (`No broken requirements found` in `.venv`, isolated test venv, and Docker runtime).
- **Dependency Security Audit (`pip-audit` & `pip-audit -r requirements.txt`):** **0 remaining findings** on remediated packages (`gradio` `5.50.0 -> 6.33.0`, `pillow` `11.3.0 -> 13.0.0`, `starlette` `0.52.1 -> 1.10.0`, `scikit-learn==1.8.0` preserved, `pandas==2.3.3`); **4 unpatched upstream findings** newly reported (`2026-12-11`) in transitive dependency `orjson==3.13.0` (`PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406`, latest PyPI version, no fix version released yet; not suppressed).
- **Inference Performance (Measured on Champion `DecisionTree` over `35,099` untouched test URLs):** `0.00894 s` total (`0.2547 ms / 1,000 URLs`).

---

## 3. System, CI & Deployment Verification Checklist

| Check | Status | Notes |
| :--- | :--- | :--- |
| Phase 1 UCI PhiUSIIL Download, ETL & PySpark | **PASS** | `235,362` cleaned rows, `0` domain overlap |
| Phase 2 5-Model Training & MLflow `@champion` | **PASS** | `PhishGuardChampion` v1 registered in `sqlite:///mlruns.db` |
| Dependency Security Remediation (`pip-audit`) | **PARTIAL (BLOCKED BY UPSTREAM)** | 99 original findings across `gradio`, `pillow`, and `starlette` reduced to 0; 4 newly disclosed unpatched advisories remain on transitive `orjson==3.13.0` (`PYSEC-2026-4403`..`4406`, no fix released; Stage 10 gate blocks deploy) |
| Gradio 6 Migration & Manual Browser Verification (All 6 Tabs) | **PASS** | `theme`/`css` moved to `launch()`; manual browser verification completed across Dashboard, URL Scanner, Batch Analysis, Model Performance, Threat Intelligence, and About Project |
| Gradio App Initialization & Real Champion Inference | **PASS** | `create_app()` + `SHAP TreeExplainer` verified (`Legitimate` / `Phishing` single-URL predictions) |
| Docker Image Build & Container Verification | **PASS** | `phishguard-ai:remediated` built on `python:3.12-slim`; `HEALTHCHECK` `healthy`, HTTP `200`, container `pip check`, and inference verified |
| Jenkins Pipeline Execution (`Jenkinsfile`) | **NOT TESTED** | 11-stage `Jenkinsfile` updated (`DEPLOY_TO_HF` CI vs CD parameter, `UNSTABLE` CI audit mode, blocking CD audit gate, JUnit & artifact archiving); requires live Jenkins controller execution |
| Hugging Face Space Deployment | **NOT TESTED** | CPU-only Gradio Space bundle (`sdk: gradio`, `sdk_version: 6.33.0`, `python_version: "3.12"`, `app_file: app.py`) verified locally; deployment withheld due to Stage 10 `orjson` audit gate and pending user approval |
