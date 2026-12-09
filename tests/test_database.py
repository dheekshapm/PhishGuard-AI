"""Unit tests for SQLite star-schema database operations and privacy guarantees."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.database import (
    get_dashboard_summary,
    init_db,
    log_batch_prediction_records,
    log_prediction_record,
)
from src.security import hash_url


def test_star_schema_initialization_and_logging(tmp_path: Path) -> None:
    db_path = tmp_path / "star.db"
    init_db(db_path)

    secret_url = "https://example.com/reset?token=SECRET_TOKEN_123"
    log_prediction_record(
        {
            "url_hash": hash_url(secret_url),
            "raw_url": secret_url,
            "domain_group": "example.com",
            "url_length": len(secret_url),
            "is_https": 1,
            "predicted_label": "Legitimate",
            "phishing_probability": 0.12,
            "heuristic_risk_score": 0.05,
            "risk_level": "Low",
            "inference_ms": 1.5,
            "source_mode": "single",
            "model_name": "XGBoost",
            "model_version": "1",
            "mlflow_run_id": "run123",
            "trained_at": "2026-12-09T00:00:00Z",
        },
        db_path=db_path,
        store_raw_url=False,
    )

    log_batch_prediction_records(
        [
            {
                "url_hash": hash_url("http://192.0.2.10/login"),
                "raw_url": "http://192.0.2.10/login",
                "domain_group": "192.0.2.10",
                "url_length": 23,
                "is_https": 0,
                "predicted_label": "Phishing",
                "phishing_probability": 0.94,
                "heuristic_risk_score": 0.60,
                "risk_level": "High",
                "inference_ms": 0.8,
                "source_mode": "batch",
                "model_name": "XGBoost",
                "model_version": "1",
                "mlflow_run_id": "run123",
                "trained_at": "2026-12-09T00:00:00Z",
            }
        ],
        db_path=db_path,
        store_raw_url=False,
    )

    summary = get_dashboard_summary(db_path=db_path)
    assert summary["total_analyzed"] == 2
    assert summary["phishing_detected"] == 1
    assert summary["lower_risk_detected"] == 1
    assert len(summary["recent_history"]) == 2

    # Ensure raw URL / sensitive token is NEVER stored when store_raw_url=False
    with sqlite3.connect(db_path) as conn:
        raw_vals = conn.execute("SELECT raw_url_redacted FROM fact_predictions").fetchall()
        assert all(v[0] is None for v in raw_vals)
