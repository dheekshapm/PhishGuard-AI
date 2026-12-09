# Database & Dimensional Data Model Design – PhishGuard AI

## 1. Overview & Privacy Design
PhishGuard AI uses **SQLite** (`data/phishguard.db`) for both ETL provenance (`etl_runs`) and analytical prediction telemetry using a **normalized Star Schema**.

- **Privacy-by-Design:** Submitted URLs often contain authentication tokens, password-reset keys, or PII in query parameters. Therefore, `fact_predictions.raw_url_redacted` remains `NULL` (`STORE_RAW_URLS=false` by default). Only a deterministic **SHA-256 hash** (`url_hash`) and the extracted **registered domain group** (`dim_domain.domain_group`) are persisted.
- **Ephemeral Cloud Storage Notice:** On free-tier Hugging Face Spaces, the local filesystem (including `data/phishguard.db`) is temporary and resets whenever the Space container restarts or rebuilds.

---

## 2. Entity-Relationship (ER) & Star Schema Diagram

```mermaid
erDiagram
    dim_date ||--o{ fact_predictions : "date_key"
    dim_domain ||--o{ fact_predictions : "domain_key"
    dim_risk ||--o{ fact_predictions : "risk_key"
    dim_model ||--o{ fact_predictions : "model_key"

    dim_date {
        INTEGER date_key PK
        TEXT full_date UK
        INTEGER year
        INTEGER month
        INTEGER day
        TEXT day_of_week
    }

    dim_domain {
        INTEGER domain_key PK
        TEXT domain_group UK
        TEXT tld
        INTEGER is_ip_literal
    }

    dim_risk {
        INTEGER risk_key PK
        TEXT risk_level UK
        REAL min_probability
        REAL max_probability
        TEXT description
    }

    dim_model {
        INTEGER model_key PK
        TEXT model_name
        TEXT model_version
        TEXT mlflow_run_id
        TEXT trained_at
    }

    fact_predictions {
        INTEGER prediction_id PK
        TEXT analyzed_at
        TEXT url_hash
        TEXT raw_url_redacted
        INTEGER url_length
        INTEGER is_https
        TEXT predicted_label
        REAL phishing_probability
        REAL heuristic_risk_score
        REAL inference_ms
        TEXT source_mode
        INTEGER date_key FK
        INTEGER domain_key FK
        INTEGER risk_key FK
        INTEGER model_key FK
    }
```

---

## 3. SQL Schema (DDL)
Implemented in [`src/database.py`](../src/database.py):
- `dim_date`: Calendar dimension keyed by `YYYYMMDD`.
- `dim_domain`: Unique registered domain groups with extracted TLD and IP-literal indicator.
- `dim_risk`: Pre-seeded reference dimension (`1=Low`, `2=Medium`, `3=High`).
- `dim_model`: Model version and MLflow run provenance.
- `fact_predictions`: Grain = one URL analysis event (`single` or `batch`), indexed on `analyzed_at`, `date_key`, and `risk_key`.

---

## 4. Sample Analytical SQL Queries

### Query 1: Daily Phishing vs. Legitimate Trend
```sql
SELECT
    d.full_date,
    COUNT(*) AS total_urls,
    SUM(CASE WHEN f.predicted_label = 'Phishing' THEN 1 ELSE 0 END) AS phishing_urls,
    ROUND(AVG(f.phishing_probability), 4) AS avg_phishing_prob
FROM fact_predictions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.full_date
ORDER BY d.full_date DESC;
```

### Query 2: Risk Tier Breakdown by Protocol (HTTPS Caveat Analysis)
```sql
SELECT
    CASE WHEN f.is_https = 1 THEN 'HTTPS' ELSE 'HTTP' END AS scheme,
    r.risk_level,
    COUNT(*) AS url_count,
    ROUND(AVG(f.heuristic_risk_score), 3) AS avg_heuristic_score
FROM fact_predictions f
JOIN dim_risk r ON f.risk_key = r.risk_key
GROUP BY f.is_https, r.risk_level
ORDER BY scheme, r.risk_key;
```

### Query 3: Top High-Risk Domains & Average Latency by Model Version
```sql
SELECT
    m.model_name,
    m.model_version,
    dom.domain_group,
    COUNT(*) AS high_risk_hits,
    ROUND(AVG(f.inference_ms), 2) AS avg_latency_ms
FROM fact_predictions f
JOIN dim_model m ON f.model_key = m.model_key
JOIN dim_domain dom ON f.domain_key = dom.domain_key
JOIN dim_risk r ON f.risk_key = r.risk_key
WHERE r.risk_level = 'High'
GROUP BY m.model_name, m.model_version, dom.domain_group
ORDER BY high_risk_hits DESC
LIMIT 10;
```
