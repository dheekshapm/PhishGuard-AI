"""Tests for UCI PhiUSIIL data loader schema validation and ETL pipeline."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src.config import FEATURE_COLUMNS
from src.data_loader import validate_raw_schema
from src.etl import run_etl_pipeline


def _build_synthetic_uci_csv(csv_path: Path) -> Path:
    rows: list[dict[str, object]] = []
    # 25 distinct legitimate domains (UCI label=1) + 25 distinct phishing domains (UCI label=0)
    for i in range(25):
        rows.append({"URL": f"https://legit-site-{i}.org/home", "label": 1})
        rows.append({"URL": f"https://legit-site-{i}.org/about", "label": 1})
        rows.append({"URL": f"http://phish-lure-{i}.net/login/verify?id={i}", "label": 0})
        rows.append({"URL": f"http://phish-lure-{i}.net/update-password", "label": 0})

    # Add duplicate, conflicting, missing, and invalid rows
    rows.append({"URL": "https://legit-site-0.org/home", "label": 1})  # duplicate
    rows.append({"URL": "https://conflict.example.com/login", "label": 1})
    rows.append({"URL": "https://conflict.example.com/login", "label": 0})  # conflict
    rows.append({"URL": None, "label": 1})  # missing URL
    rows.append({"URL": "javascript:alert(1)", "label": 0})  # invalid/unsafe URL

    pd.DataFrame(rows).to_csv(csv_path, index=False)
    return csv_path


def test_validate_raw_schema_rejects_missing_columns(tmp_path: Path) -> None:
    bad_csv = tmp_path / "bad.csv"
    pd.DataFrame({"wrong_col": ["https://example.com"]}).to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="missing required columns"):
        validate_raw_schema(bad_csv)


def test_etl_pipeline_cleans_dedups_and_prevents_domain_leakage(tmp_path: Path) -> None:
    raw_csv = _build_synthetic_uci_csv(tmp_path / "synthetic_phiusiil.csv")
    out_dir = tmp_path / "processed"
    db_path = tmp_path / "test_phishguard.db"

    report = run_etl_pipeline(
        raw_csv_path=raw_csv,
        output_dir=out_dir,
        sqlite_db_path=db_path,
    )

    assert report["counts"]["missing_removed"] == 1
    assert report["counts"]["invalid_url_removed"] == 1
    assert report["counts"]["conflicting_rows_removed"] == 2
    assert report["counts"]["duplicate_rows_removed"] == 1
    assert report["counts"]["cleaned_rows"] == 100
    assert report["counts"]["null_feature_cells"] == 0
    assert report["counts"]["domain_overlap_across_splits"] == 0

    train_df = pd.read_parquet(out_dir / "train.parquet")
    val_df = pd.read_parquet(out_dir / "val.parquet")
    test_df = pd.read_parquet(out_dir / "test.parquet")

    assert len(train_df) + len(val_df) + len(test_df) == 100
    for col in FEATURE_COLUMNS:
        assert col in train_df.columns

    # Verify domain grouping prevents leakage
    assert set(train_df["domain_group"]).isdisjoint(set(val_df["domain_group"]))
    assert set(train_df["domain_group"]).isdisjoint(set(test_df["domain_group"]))
    assert set(val_df["domain_group"]).isdisjoint(set(test_df["domain_group"]))

    # Verify target mapping: phishing URLs mapped to is_phishing=1
    phish_rows = train_df[train_df["url"].str.contains("phish-lure")]
    assert (phish_rows["is_phishing"] == 1).all()

    # Verify SQLite ETL metadata recorded
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT cleaned_rows, phishing_rows, legitimate_rows FROM etl_runs").fetchone()
        assert row == (100, 50, 50)
