"""Official UCI PhiUSIIL Phishing URL Dataset loader and verifier."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from src.config import (
    RAW_CSV_PATH,
    RAW_DATA_DIR,
    RAW_ZIP_PATH,
    UCI_CITATION_DATASET,
    UCI_CITATION_PAPER,
    UCI_DATASET_ID,
    UCI_DATASET_NAME,
    UCI_LICENSE,
    UCI_SOURCE_URL,
    UCI_ZIP_URL,
    ensure_directories,
)

REQUIRED_RAW_COLUMNS = {"URL", "label"}


def compute_file_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a local file for dataset versioning."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def download_phiusiil_dataset(force: bool = False, timeout: int = 120) -> Path:
    """Download and extract the official UCI PhiUSIIL Phishing URL Dataset CSV.

    Note: This only fetches the dataset archive from archive.ics.uci.edu and never
    visits or accesses any URL listed inside the dataset.
    """
    ensure_directories()
    if RAW_CSV_PATH.exists() and not force:
        return RAW_CSV_PATH

    response = requests.get(UCI_ZIP_URL, stream=True, timeout=timeout)
    response.raise_for_status()

    with RAW_ZIP_PATH.open("wb") as fh:
        for chunk in response.iter_content(chunk_size=65536):
            if chunk:
                fh.write(chunk)

    with zipfile.ZipFile(RAW_ZIP_PATH, "r") as zf:
        csv_members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
        if not csv_members:
            raise FileNotFoundError("No CSV file found inside downloaded UCI zip archive.")
        target_member = csv_members[0]
        zf.extract(target_member, RAW_DATA_DIR)
        extracted_path = RAW_DATA_DIR / target_member
        if extracted_path != RAW_CSV_PATH:
            extracted_path.replace(RAW_CSV_PATH)

    return RAW_CSV_PATH


def validate_raw_schema(csv_path: Path = RAW_CSV_PATH) -> dict[str, Any]:
    """Validate raw dataset schema and gather official dataset provenance metadata."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Raw dataset CSV not found at {csv_path}")

    header_df = pd.read_csv(csv_path, nrows=5)
    columns = list(header_df.columns)
    missing_cols = sorted(REQUIRED_RAW_COLUMNS - set(columns))
    if missing_cols:
        raise ValueError(f"Raw dataset missing required columns: {missing_cols}")

    label_series = pd.read_csv(csv_path, usecols=["label"])["label"]
    value_counts = label_series.value_counts(dropna=False).to_dict()

    # In UCI PhiUSIIL: label=1 -> legitimate, label=0 -> phishing
    legitimate_count = int(value_counts.get(1, 0))
    phishing_count = int(value_counts.get(0, 0))

    return {
        "dataset_id": UCI_DATASET_ID,
        "dataset_name": UCI_DATASET_NAME,
        "source_url": UCI_SOURCE_URL,
        "download_url": UCI_ZIP_URL,
        "license": UCI_LICENSE,
        "citation_dataset": UCI_CITATION_DATASET,
        "citation_paper": UCI_CITATION_PAPER,
        "csv_path": str(csv_path),
        "sha256": compute_file_sha256(csv_path),
        "raw_row_count": len(label_series),
        "raw_column_count": len(columns),
        "label_meaning": {
            "raw_1": "legitimate (mapped to is_phishing=0)",
            "raw_0": "phishing (mapped to is_phishing=1)",
        },
        "raw_class_distribution": {
            "legitimate_raw_1": legitimate_count,
            "phishing_raw_0": phishing_count,
        },
    }
