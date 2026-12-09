"""SQLite normalized & star-schema persistence layer for PhishGuard AI.

Privacy-by-design:
- Stores SHA-256 URL hashes and extracted registered-domain groups rather than
  raw URLs (which may contain sensitive query tokens or session IDs).
- Uses parameterized SQL queries exclusively to prevent SQL injection.
"""

from __future__ import annotations

import ipaddress
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.config import SQLITE_DB_PATH, STORE_RAW_URLS

RISK_DIMENSION_SEED = (
    (1, "Low", 0.0, 0.30, "Lower phishing probability and minimal suspicious structural indicators."),
    (2, "Medium", 0.30, 0.70, "Moderate phishing probability or mixed structural warning indicators."),
    (3, "High", 0.70, 1.00, "High phishing probability and/or strong malicious lexical indicators."),
)

RISK_LEVEL_TO_KEY = {"Low": 1, "Medium": 2, "High": 3}


def _extract_tld(domain_group: str) -> str:
    if not domain_group or domain_group == "invalid":
        return "unknown"
    try:
        ipaddress.ip_address(domain_group.strip("[]"))
        return "ip_literal"
    except ValueError:
        parts = [p for p in domain_group.split(".") if p]
        return parts[-1].lower() if parts else "unknown"


def _is_ip_literal(domain_group: str) -> int:
    try:
        ipaddress.ip_address(domain_group.strip("[]"))
        return 1
    except ValueError:
        return 0


def init_db(db_path: Path = SQLITE_DB_PATH) -> None:
    """Initialize SQLite star-schema tables, foreign keys, and reference seeds."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS dim_date (
                date_key INTEGER PRIMARY KEY,
                full_date TEXT NOT NULL UNIQUE,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                day_of_week TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS dim_domain (
                domain_key INTEGER PRIMARY KEY AUTOINCREMENT,
                domain_group TEXT NOT NULL UNIQUE,
                tld TEXT NOT NULL,
                is_ip_literal INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS dim_risk (
                risk_key INTEGER PRIMARY KEY,
                risk_level TEXT NOT NULL UNIQUE,
                min_probability REAL NOT NULL,
                max_probability REAL NOT NULL,
                description TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS dim_model (
                model_key INTEGER PRIMARY KEY AUTOINCREMENT,
                model_name TEXT NOT NULL,
                model_version TEXT NOT NULL,
                mlflow_run_id TEXT NOT NULL,
                trained_at TEXT NOT NULL,
                UNIQUE(model_name, model_version)
            );

            CREATE TABLE IF NOT EXISTS fact_predictions (
                prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                analyzed_at TEXT NOT NULL,
                url_hash TEXT NOT NULL,
                raw_url_redacted TEXT,
                url_length INTEGER NOT NULL,
                is_https INTEGER NOT NULL,
                predicted_label TEXT NOT NULL,
                phishing_probability REAL NOT NULL,
                heuristic_risk_score REAL NOT NULL,
                inference_ms REAL NOT NULL,
                source_mode TEXT NOT NULL DEFAULT 'single',
                date_key INTEGER NOT NULL,
                domain_key INTEGER NOT NULL,
                risk_key INTEGER NOT NULL,
                model_key INTEGER NOT NULL,
                FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
                FOREIGN KEY (domain_key) REFERENCES dim_domain(domain_key),
                FOREIGN KEY (risk_key) REFERENCES dim_risk(risk_key),
                FOREIGN KEY (model_key) REFERENCES dim_model(model_key)
            );

            CREATE INDEX IF NOT EXISTS idx_fact_analyzed_at ON fact_predictions(analyzed_at);
            CREATE INDEX IF NOT EXISTS idx_fact_date_key ON fact_predictions(date_key);
            CREATE INDEX IF NOT EXISTS idx_fact_risk_key ON fact_predictions(risk_key);
            """
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO dim_risk (
                risk_key, risk_level, min_probability, max_probability, description
            ) VALUES (?, ?, ?, ?, ?)
            """,
            RISK_DIMENSION_SEED,
        )
        conn.commit()


def _upsert_date(conn: sqlite3.Connection, dt: datetime) -> int:
    date_key = int(dt.strftime("%Y%m%d"))
    conn.execute(
        """
        INSERT OR IGNORE INTO dim_date (date_key, full_date, year, month, day, day_of_week)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (date_key, dt.strftime("%Y-%m-%d"), dt.year, dt.month, dt.day, dt.strftime("%A")),
    )
    return date_key


def _upsert_domain(conn: sqlite3.Connection, domain_group: str) -> int:
    clean_domain = (domain_group or "invalid").lower()
    conn.execute(
        """
        INSERT OR IGNORE INTO dim_domain (domain_group, tld, is_ip_literal)
        VALUES (?, ?, ?)
        """,
        (clean_domain, _extract_tld(clean_domain), _is_ip_literal(clean_domain)),
    )
    row = conn.execute(
        "SELECT domain_key FROM dim_domain WHERE domain_group = ?",
        (clean_domain,),
    ).fetchone()
    return int(row[0])


def _upsert_model(
    conn: sqlite3.Connection,
    model_name: str,
    model_version: str,
    mlflow_run_id: str,
    trained_at: str,
) -> int:
    conn.execute(
        """
        INSERT OR IGNORE INTO dim_model (model_name, model_version, mlflow_run_id, trained_at)
        VALUES (?, ?, ?, ?)
        """,
        (model_name, model_version, mlflow_run_id, trained_at),
    )
    row = conn.execute(
        "SELECT model_key FROM dim_model WHERE model_name = ? AND model_version = ?",
        (model_name, model_version),
    ).fetchone()
    return int(row[0])


def log_prediction_record(
    record: dict[str, Any],
    db_path: Path = SQLITE_DB_PATH,
    store_raw_url: bool = STORE_RAW_URLS,
) -> None:
    """Persist a single prediction event into the SQLite star schema."""
    log_batch_prediction_records([record], db_path=db_path, store_raw_url=store_raw_url)


def log_batch_prediction_records(
    records: list[dict[str, Any]],
    db_path: Path = SQLITE_DB_PATH,
    store_raw_url: bool = STORE_RAW_URLS,
) -> None:
    """Persist multiple prediction events inside one atomic SQLite transaction."""
    if not records:
        return
    init_db(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        for rec in records:
            dt = datetime.now(UTC)
            date_key = _upsert_date(conn, dt)
            domain_key = _upsert_domain(conn, str(rec.get("domain_group", "invalid")))
            model_key = _upsert_model(
                conn,
                str(rec.get("model_name", "unknown")),
                str(rec.get("model_version", "1")),
                str(rec.get("mlflow_run_id", "local")),
                str(rec.get("trained_at", dt.isoformat())),
            )
            risk_level = str(rec.get("risk_level", "Medium"))
            risk_key = RISK_LEVEL_TO_KEY.get(risk_level, 2)
            raw_val = str(rec.get("raw_url", "")) if store_raw_url else None

            conn.execute(
                """
                INSERT INTO fact_predictions (
                    analyzed_at, url_hash, raw_url_redacted, url_length, is_https,
                    predicted_label, phishing_probability, heuristic_risk_score,
                    inference_ms, source_mode, date_key, domain_key, risk_key, model_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dt.isoformat(),
                    str(rec["url_hash"]),
                    raw_val,
                    int(rec["url_length"]),
                    int(rec["is_https"]),
                    str(rec["predicted_label"]),
                    float(rec["phishing_probability"]),
                    float(rec["heuristic_risk_score"]),
                    float(rec["inference_ms"]),
                    str(rec.get("source_mode", "single")),
                    date_key,
                    domain_key,
                    risk_key,
                    model_key,
                ),
            )
        conn.commit()


def get_dashboard_summary(
    db_path: Path = SQLITE_DB_PATH,
    recent_limit: int = 15,
) -> dict[str, Any]:
    """Query actual application analytics from the SQLite star schema."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row

        totals = conn.execute(
            """
            SELECT
                COUNT(*) AS total_analyzed,
                COALESCE(SUM(CASE WHEN predicted_label = 'Phishing' THEN 1 ELSE 0 END), 0) AS phishing_detected,
                COALESCE(SUM(CASE WHEN predicted_label = 'Legitimate' THEN 1 ELSE 0 END), 0) AS lower_risk_detected,
                COALESCE(ROUND(AVG(phishing_probability), 4), 0.0) AS avg_phishing_probability
            FROM fact_predictions
            """
        ).fetchone()

        risk_rows = conn.execute(
            """
            SELECT
                r.risk_level,
                COUNT(f.prediction_id) AS count
            FROM dim_risk r
            LEFT JOIN fact_predictions f ON f.risk_key = r.risk_key
            GROUP BY r.risk_key, r.risk_level
            ORDER BY r.risk_key
            """
        ).fetchall()

        trend_rows = conn.execute(
            """
            SELECT
                d.full_date AS date,
                COUNT(*) AS total_urls,
                SUM(CASE WHEN f.predicted_label = 'Phishing' THEN 1 ELSE 0 END) AS phishing_urls,
                SUM(CASE WHEN f.predicted_label = 'Legitimate' THEN 1 ELSE 0 END) AS legitimate_urls
            FROM fact_predictions f
            JOIN dim_date d ON f.date_key = d.date_key
            GROUP BY d.full_date
            ORDER BY d.full_date ASC
            LIMIT 30
            """
        ).fetchall()

        recent_rows = conn.execute(
            """
            SELECT
                SUBSTR(f.analyzed_at, 1, 19) AS analyzed_at_utc,
                SUBSTR(f.url_hash, 1, 12) || '...' AS anonymized_url_hash,
                dom.domain_group AS domain,
                f.predicted_label,
                ROUND(f.phishing_probability, 4) AS model_probability,
                r.risk_level,
                f.source_mode
            FROM fact_predictions f
            JOIN dim_domain dom ON f.domain_key = dom.domain_key
            JOIN dim_risk r ON f.risk_key = r.risk_key
            ORDER BY f.prediction_id DESC
            LIMIT ?
            """,
            (int(recent_limit),),
        ).fetchall()

        return {
            "total_analyzed": int(totals["total_analyzed"]),
            "phishing_detected": int(totals["phishing_detected"]),
            "lower_risk_detected": int(totals["lower_risk_detected"]),
            "avg_phishing_probability": float(totals["avg_phishing_probability"]),
            "risk_distribution": [dict(r) for r in risk_rows],
            "daily_trends": [dict(r) for r in trend_rows],
            "recent_history": [dict(r) for r in recent_rows],
        }
