"""Reproducible ETL pipeline for PhishGuard AI.

Extract -> Transform -> Load:
- Extracts raw UCI PhiUSIIL CSV and validates schema.
- Cleans missing/invalid URLs, resolves conflicting labels, deduplicates URLs,
  normalizes labels (is_phishing: 1=phishing, 0=legitimate), and computes
  shared lexical/structural URL features.
- Performs domain-grouped stratified train/validation/test splitting to prevent
  data leakage across URLs from the same registered domain.
- Saves Parquet files and validation reports, and records ETL metadata in SQLite.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from src.config import (
    CLEANED_PARQUET_PATH,
    FEATURE_COLUMNS,
    RANDOM_STATE,
    RAW_CSV_PATH,
    SQLITE_DB_PATH,
    TEST_PARQUET_PATH,
    TRAIN_PARQUET_PATH,
    VAL_PARQUET_PATH,
    VALIDATION_REPORT_PATH,
    ensure_directories,
)
from src.data_loader import compute_file_sha256, validate_raw_schema
from src.features import extract_domain_group, extract_features_batch
from src.security import validate_url


def _split_domain_grouped(
    df: pd.DataFrame, random_state: int = RANDOM_STATE
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split DataFrame into 70/15/15 train/val/test stratified by label and grouped by domain."""
    if len(df) < 20 or df["domain_group"].nunique() < 20:
        raise ValueError(
            "Dataset too small or has too few unique domain groups for 20-fold grouped splitting."
        )

    splitter = StratifiedGroupKFold(
        n_splits=20, shuffle=True, random_state=random_state
    )
    fold_assignments = np.empty(len(df), dtype=int)
    for fold_idx, (_, test_idx) in enumerate(
        splitter.split(df, df["is_phishing"], df["domain_group"])
    ):
        fold_assignments[test_idx] = fold_idx

    train_df = df[fold_assignments < 14].copy().reset_index(drop=True)
    val_df = df[(fold_assignments >= 14) & (fold_assignments < 17)].copy().reset_index(drop=True)
    test_df = df[fold_assignments >= 17].copy().reset_index(drop=True)
    return train_df, val_df, test_df


def _record_etl_metadata_sqlite(report: dict[str, Any], db_path: Path = SQLITE_DB_PATH) -> None:
    """Persist ETL run summary and dataset provenance into SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS etl_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                executed_at TEXT NOT NULL,
                dataset_name TEXT NOT NULL,
                dataset_sha256 TEXT NOT NULL,
                raw_rows INTEGER NOT NULL,
                cleaned_rows INTEGER NOT NULL,
                train_rows INTEGER NOT NULL,
                val_rows INTEGER NOT NULL,
                test_rows INTEGER NOT NULL,
                phishing_rows INTEGER NOT NULL,
                legitimate_rows INTEGER NOT NULL,
                report_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO etl_runs (
                executed_at, dataset_name, dataset_sha256,
                raw_rows, cleaned_rows, train_rows, val_rows, test_rows,
                phishing_rows, legitimate_rows, report_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report["executed_at"],
                report["dataset"]["dataset_name"],
                report["dataset"]["sha256"],
                report["counts"]["raw_rows"],
                report["counts"]["cleaned_rows"],
                report["splits"]["train"]["rows"],
                report["splits"]["val"]["rows"],
                report["splits"]["test"]["rows"],
                report["cleaned_class_distribution"]["phishing_1"],
                report["cleaned_class_distribution"]["legitimate_0"],
                json.dumps(report),
            ),
        )
        conn.commit()


def run_etl_pipeline(
    raw_csv_path: Path = RAW_CSV_PATH,
    output_dir: Path | None = None,
    sqlite_db_path: Path = SQLITE_DB_PATH,
    max_rows: int | None = None,
) -> dict[str, Any]:
    """Execute the full Extract-Transform-Load pipeline and return the validation report."""
    ensure_directories()
    if output_dir is None:
        cleaned_path = CLEANED_PARQUET_PATH
        train_path = TRAIN_PARQUET_PATH
        val_path = VAL_PARQUET_PATH
        test_path = TEST_PARQUET_PATH
        report_path = VALIDATION_REPORT_PATH
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        cleaned_path = output_dir / "cleaned_urls.parquet"
        train_path = output_dir / "train.parquet"
        val_path = output_dir / "val.parquet"
        test_path = output_dir / "test.parquet"
        report_path = output_dir / "validation_report.json"

    # 1. EXTRACT & VALIDATE
    dataset_meta = validate_raw_schema(raw_csv_path)
    raw_df = pd.read_csv(raw_csv_path, usecols=["URL", "label"], dtype={"URL": "string"})
    raw_rows = len(raw_df)

    if max_rows is not None and max_rows < raw_rows:
        # Stratified sample before cleaning if explicitly capped (e.g., unit tests)
        raw_df = (
            raw_df.groupby("label", group_keys=False)
            .apply(lambda g: g.sample(n=max(1, round(max_rows * len(g) / raw_rows)), random_state=RANDOM_STATE))
            .reset_index(drop=True)
        )

    # 2. TRANSFORM: MISSING, INVALID, LABEL MAPPING, CONFLICTS, DEDUP
    missing_mask = raw_df["URL"].isna() | raw_df["label"].isna()
    missing_removed = int(missing_mask.sum())
    df = raw_df.loc[~missing_mask].copy()

    df["URL"] = df["URL"].astype(str).str.strip()
    valid_label_mask = df["label"].isin([0, 1])
    invalid_label_removed = int((~valid_label_mask).sum())
    df = df.loc[valid_label_mask].copy()

    # Validate URL syntax safely without network access
    validity_flags = [validate_url(u).is_valid for u in df["URL"].tolist()]
    invalid_url_mask = ~pd.Series(validity_flags, index=df.index)
    invalid_url_removed = int(invalid_url_mask.sum())
    df = df.loc[~invalid_url_mask].copy()

    # Map UCI label (1=legitimate, 0=phishing) -> standard is_phishing (1=phishing, 0=legitimate)
    df["is_phishing"] = (df["label"].astype(int) == 0).astype(int)

    # Remove conflicting URLs (same URL mapped to both phishing and legitimate)
    label_nunique = df.groupby("URL")["is_phishing"].transform("nunique")
    conflict_mask = label_nunique > 1
    conflicting_rows_removed = int(conflict_mask.sum())
    df = df.loc[~conflict_mask].copy()

    # Deduplicate exact URLs
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["URL"], keep="first").reset_index(drop=True)
    duplicate_rows_removed = int(before_dedup - len(df))

    # Extract domain group & pure lexical/structural URL features
    df["domain_group"] = [extract_domain_group(u) for u in df["URL"].tolist()]
    features_df = extract_features_batch(df["URL"].tolist())
    cleaned_df = pd.concat(
        [
            df[["URL", "domain_group", "is_phishing"]].rename(columns={"URL": "url"}),
            features_df,
        ],
        axis=1,
    )

    # Verify zero nulls in final feature matrix
    null_feature_cells = int(cleaned_df[FEATURE_COLUMNS].isna().sum().sum())
    if null_feature_cells > 0:
        raise ValueError(f"Feature extraction produced {null_feature_cells} null cells.")

    # Domain-grouped train/val/test splits
    train_df, val_df, test_df = _split_domain_grouped(cleaned_df, random_state=RANDOM_STATE)

    train_domains = set(train_df["domain_group"])
    val_domains = set(val_df["domain_group"])
    test_domains = set(test_df["domain_group"])
    domain_overlap_count = (
        len(train_domains & val_domains)
        + len(train_domains & test_domains)
        + len(val_domains & test_domains)
    )
    if domain_overlap_count != 0:
        raise RuntimeError(f"Domain leakage detected across splits: {domain_overlap_count}")

    # 3. LOAD: SAVE PARQUET & VALIDATION REPORT & SQLITE METADATA
    cleaned_df.to_parquet(cleaned_path, index=False)
    train_df.to_parquet(train_path, index=False)
    val_df.to_parquet(val_path, index=False)
    test_df.to_parquet(test_path, index=False)

    def _split_stats(split_df: pd.DataFrame) -> dict[str, Any]:
        phish = int((split_df["is_phishing"] == 1).sum())
        legit = int((split_df["is_phishing"] == 0).sum())
        return {
            "rows": len(split_df),
            "phishing_1": phish,
            "legitimate_0": legit,
            "phishing_rate": round(phish / max(len(split_df), 1), 4),
            "unique_domains": int(split_df["domain_group"].nunique()),
        }

    phishing_total = int((cleaned_df["is_phishing"] == 1).sum())
    legitimate_total = int((cleaned_df["is_phishing"] == 0).sum())

    report: dict[str, Any] = {
        "executed_at": datetime.now(UTC).isoformat(),
        "dataset": {
            "dataset_id": dataset_meta["dataset_id"],
            "dataset_name": dataset_meta["dataset_name"],
            "source_url": dataset_meta["source_url"],
            "license": dataset_meta["license"],
            "sha256": compute_file_sha256(raw_csv_path),
            "label_mapping": "UCI label=0 -> is_phishing=1 (phishing); UCI label=1 -> is_phishing=0 (legitimate)",
        },
        "counts": {
            "raw_rows": raw_rows,
            "sampled_input_rows": len(raw_df),
            "missing_removed": missing_removed,
            "invalid_label_removed": invalid_label_removed,
            "invalid_url_removed": invalid_url_removed,
            "conflicting_rows_removed": conflicting_rows_removed,
            "duplicate_rows_removed": duplicate_rows_removed,
            "cleaned_rows": len(cleaned_df),
            "unique_domain_groups": int(cleaned_df["domain_group"].nunique()),
            "feature_count": len(FEATURE_COLUMNS),
            "null_feature_cells": null_feature_cells,
            "domain_overlap_across_splits": domain_overlap_count,
        },
        "cleaned_class_distribution": {
            "phishing_1": phishing_total,
            "legitimate_0": legitimate_total,
            "phishing_rate": round(phishing_total / max(len(cleaned_df), 1), 4),
        },
        "splits": {
            "train": _split_stats(train_df),
            "val": _split_stats(val_df),
            "test": _split_stats(test_df),
        },
        "outputs": {
            "cleaned_parquet": str(cleaned_path),
            "train_parquet": str(train_path),
            "val_parquet": str(val_path),
            "test_parquet": str(test_path),
        },
    }

    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    _record_etl_metadata_sqlite(report, db_path=sqlite_db_path)
    return report
