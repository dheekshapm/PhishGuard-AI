"""Unit tests for UCI PhiUSIIL data loader metadata and checksum computation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data_loader import compute_file_sha256, validate_raw_schema


def test_compute_file_sha256_deterministic(tmp_path: Path) -> None:
    f = tmp_path / "sample.csv"
    f.write_text("URL,label\nhttps://example.com,1\n", encoding="utf-8")
    h1 = compute_file_sha256(f)
    h2 = compute_file_sha256(f)
    assert h1 == h2
    assert len(h1) == 64


def test_validate_raw_schema_extracts_counts(tmp_path: Path) -> None:
    csv_path = tmp_path / "phiusiil.csv"
    pd.DataFrame(
        {
            "URL": ["https://example.com", "http://phish.example.net/login"],
            "label": [1, 0],
        }
    ).to_csv(csv_path, index=False)

    meta = validate_raw_schema(csv_path)
    assert meta["dataset_id"] == 967
    assert meta["license"] == "CC BY 4.0"
    assert meta["raw_row_count"] == 2
    assert meta["raw_class_distribution"]["legitimate_raw_1"] == 1
    assert meta["raw_class_distribution"]["phishing_raw_0"] == 1
