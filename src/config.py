"""Central configuration for PhishGuard AI."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = BASE_DIR / "models"
ASSETS_DIR = BASE_DIR / "assets"

# Raw & Processed Dataset Paths
UCI_DATASET_ID = 967
UCI_DATASET_NAME = "PhiUSIIL Phishing URL (Website)"
UCI_SOURCE_URL = "https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset"
UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/967/phiusiil+phishing+url+dataset.zip"
UCI_LICENSE = "CC BY 4.0"
UCI_CITATION_PAPER = (
    "Prasad, A., & Chandra, S. (2023). PhiUSIIL: A diverse security profile empowered "
    "phishing URL detection framework based on similarity index and incremental learning. "
    "Computers & Security, 103545. https://doi.org/10.1016/j.cose.2023.103545"
)
UCI_CITATION_DATASET = (
    "Prasad, A., & Chandra, S. (2024). PhiUSIIL Phishing URL (Website) [Dataset]. "
    "UCI Machine Learning Repository. https://doi.org/10.1016/j.cose.2023.103545"
)

RAW_ZIP_PATH = RAW_DATA_DIR / "phiusiil_phishing_url_dataset.zip"
RAW_CSV_PATH = RAW_DATA_DIR / "PhiUSIIL_Phishing_URL_Dataset.csv"

CLEANED_PARQUET_PATH = PROCESSED_DATA_DIR / "cleaned_urls.parquet"
TRAIN_PARQUET_PATH = PROCESSED_DATA_DIR / "train.parquet"
VAL_PARQUET_PATH = PROCESSED_DATA_DIR / "val.parquet"
TEST_PARQUET_PATH = PROCESSED_DATA_DIR / "test.parquet"
VALIDATION_REPORT_PATH = PROCESSED_DATA_DIR / "validation_report.json"
SPARK_SUMMARY_PATH = PROCESSED_DATA_DIR / "spark_analytics.json"

# SQLite & Model Artifacts
SQLITE_DB_PATH = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "phishguard.db")))
if not SQLITE_DB_PATH.is_absolute():
    SQLITE_DB_PATH = BASE_DIR / SQLITE_DB_PATH

MODEL_PATH = Path(os.getenv("MODEL_PATH", str(MODELS_DIR / "champion_pipeline.joblib")))
if not MODEL_PATH.is_absolute():
    MODEL_PATH = BASE_DIR / MODEL_PATH

MODEL_METADATA_PATH = Path(
    os.getenv("MODEL_METADATA_PATH", str(MODELS_DIR / "model_metadata.json"))
)
if not MODEL_METADATA_PATH.is_absolute():
    MODEL_METADATA_PATH = BASE_DIR / MODEL_METADATA_PATH

MODEL_COMPARISON_PATH = MODELS_DIR / "model_comparison.json"

# MLflow Configuration (used in training / evaluation only)
MLFLOW_TRACKING_URI = os.getenv(
    "MLFLOW_TRACKING_URI", f"sqlite:///{(BASE_DIR / 'mlruns.db').as_posix()}"
)
MLFLOW_EXPERIMENT_NAME = os.getenv(
    "MLFLOW_EXPERIMENT_NAME", "PhishGuard-AI-URL-Classification"
)
MLFLOW_REGISTERED_MODEL_NAME = os.getenv(
    "MLFLOW_REGISTERED_MODEL_NAME", "PhishGuardChampion"
)

# Security & Privacy Settings
STORE_RAW_URLS = os.getenv("STORE_RAW_URLS", "false").strip().lower() == "true"
MAX_URL_LENGTH = int(os.getenv("MAX_URL_LENGTH", "2048"))
MAX_BATCH_FILE_SIZE_MB = float(os.getenv("MAX_BATCH_FILE_SIZE_MB", "2"))
MAX_BATCH_FILE_SIZE_BYTES = int(MAX_BATCH_FILE_SIZE_MB * 1024 * 1024)
MAX_BATCH_ROWS = int(os.getenv("MAX_BATCH_ROWS", "500"))

# Reproducibility & Split Ratios
RANDOM_STATE = 42
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15

# Probability / Risk Thresholds
# Note: Calibrated model probability P(phishing) is distinct from heuristic risk tier.
RISK_LOW_MAX = 0.30
RISK_MEDIUM_MAX = 0.70

# Shared Lexical & Structural Feature Schema (used identically in training & inference)
FEATURE_COLUMNS: list[str] = [
    "url_length",
    "hostname_length",
    "path_length",
    "query_length",
    "num_dots",
    "num_hyphens",
    "num_underscores",
    "num_slashes",
    "num_digits",
    "num_subdomains",
    "num_special_chars",
    "num_query_params",
    "has_ip_address",
    "is_https",
    "suspicious_keyword_count",
    "percent_encoding_count",
    "has_unusual_encoding",
    "has_at_symbol",
    "has_punycode",
    "has_explicit_port",
    "url_entropy",
    "hostname_entropy",
    "digit_ratio",
    "alpha_ratio",
    "tld_length",
    "is_shortener_domain",
    "has_brand_in_subdomain",
]

FEATURE_DESCRIPTIONS: dict[str, str] = {
    "url_length": "Total character length of the URL string.",
    "hostname_length": "Character length of the parsed hostname.",
    "path_length": "Character length of the URL path component.",
    "query_length": "Character length of the query string.",
    "num_dots": "Total count of '.' separators in the URL.",
    "num_hyphens": "Total count of '-' characters in the URL.",
    "num_underscores": "Total count of '_' characters in the URL.",
    "num_slashes": "Total count of '/' path separators in the URL.",
    "num_digits": "Count of numeric digits (0-9) in the URL.",
    "num_subdomains": "Estimated number of subdomain labels before the registered domain.",
    "num_special_chars": "Count of special delimiter/query characters (?, =, &, %, @, etc.).",
    "num_query_params": "Number of query string parameters parsed from the URL.",
    "has_ip_address": "Indicator (1/0) whether the hostname is a raw IPv4 or IPv6 literal.",
    "is_https": "Indicator (1/0) whether the URL uses HTTPS (not proof of legitimacy).",
    "suspicious_keyword_count": "Count of common phishing/credential lure keywords in the URL.",
    "percent_encoding_count": "Count of %XX hex-encoded sequences in the URL.",
    "has_unusual_encoding": "Indicator (1/0) for obfuscation markers (@, punycode, >=3 %XX, // in path).",
    "has_at_symbol": "Indicator (1/0) whether '@' appears in the URL (credential/host obfuscation).",
    "has_punycode": "Indicator (1/0) whether Internationalized Domain Name punycode (xn--) appears.",
    "has_explicit_port": "Indicator (1/0) whether a non-default explicit port number is present.",
    "url_entropy": "Shannon character entropy of the full URL string.",
    "hostname_entropy": "Shannon character entropy of the hostname.",
    "digit_ratio": "Proportion of numeric characters in the URL.",
    "alpha_ratio": "Proportion of alphabetic characters in the URL.",
    "tld_length": "Character length of the top-level domain label.",
    "is_shortener_domain": "Indicator (1/0) whether the hostname is a known URL shortener domain.",
    "has_brand_in_subdomain": "Indicator (1/0) whether a major brand token appears in subdomain/path off-domain.",
}


def ensure_directories() -> None:
    """Create required project data, model, and asset directories."""
    for directory in (
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        ASSETS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
