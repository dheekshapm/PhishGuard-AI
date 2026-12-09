"""Security validation, URL sanitization, and privacy helpers for PhishGuard AI."""

from __future__ import annotations

import hashlib
import html
import io
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

from src.config import MAX_BATCH_FILE_SIZE_BYTES, MAX_BATCH_ROWS, MAX_URL_LENGTH

ALLOWED_SCHEMES = {"http", "https"}
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
WHITESPACE_RE = re.compile(r"\s")
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True)
class URLValidationResult:
    """Result of validating and safely parsing a user-supplied URL string."""

    is_valid: bool
    normalized_url: str
    scheme: str
    hostname: str
    error: str | None = None


def validate_url(raw_url: str, max_length: int = MAX_URL_LENGTH) -> URLValidationResult:
    """Validate and safely parse a URL string without making any network requests.

    Args:
        raw_url: User-supplied URL string.
        max_length: Maximum permitted URL length.

    Returns:
        URLValidationResult describing validity, normalized URL, scheme, and hostname.
    """
    if not isinstance(raw_url, str):
        return URLValidationResult(False, "", "", "", "URL input must be a text string.")

    candidate = raw_url.strip()
    if not candidate:
        return URLValidationResult(False, "", "", "", "URL cannot be empty.")

    if len(candidate) > max_length:
        return URLValidationResult(
            False,
            "",
            "",
            "",
            f"URL exceeds maximum allowed length of {max_length} characters.",
        )

    if CONTROL_CHAR_RE.search(candidate):
        return URLValidationResult(
            False, "", "", "", "URL contains invalid control characters."
        )

    if WHITESPACE_RE.search(candidate):
        return URLValidationResult(
            False, "", "", "", "URL must not contain internal whitespace."
        )

    lowered = candidate.lower()
    if any(
        lowered.startswith(bad)
        for bad in ("javascript:", "data:", "vbscript:", "file:", "ftp:")
    ):
        return URLValidationResult(
            False,
            "",
            "",
            "",
            "Unsupported or potentially unsafe URL scheme. Only http:// and https:// are permitted.",
        )

    if "://" not in candidate:
        return URLValidationResult(
            False,
            "",
            "",
            "",
            "URL must start with http:// or https://.",
        )

    try:
        parsed = urlsplit(candidate)
    except ValueError as exc:
        return URLValidationResult(False, "", "", "", f"Malformed URL syntax: {exc}")

    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        return URLValidationResult(
            False,
            "",
            "",
            "",
            f"Unsupported scheme '{scheme}'. Only http and https are allowed.",
        )

    try:
        hostname = (parsed.hostname or "").strip().lower()
        _ = parsed.port  # Validates numeric port 0..65535
    except ValueError as exc:
        return URLValidationResult(False, "", "", "", f"Invalid port or host: {exc}")

    if not hostname:
        return URLValidationResult(False, "", "", "", "URL must contain a valid hostname.")

    if "." not in hostname and ":" not in hostname and hostname != "localhost":
        return URLValidationResult(
            False,
            "",
            "",
            "",
            "Hostname must be a domain name (e.g., example.com) or IP address.",
        )

    return URLValidationResult(
        is_valid=True,
        normalized_url=candidate,
        scheme=scheme,
        hostname=hostname,
        error=None,
    )


def hash_url(url: str) -> str:
    """Return a deterministic SHA-256 hex digest for privacy-preserving URL logging."""
    return hashlib.sha256(url.encode("utf-8", errors="replace")).hexdigest()


def defang_url(url: str) -> str:
    """Convert http/https URLs into non-clickable defanged text for safe UI rendering."""
    safe = html.escape(url, quote=True)
    safe = re.sub(r"^https://", "hxxps://", safe, flags=re.IGNORECASE)
    safe = re.sub(r"^http://", "hxxp://", safe, flags=re.IGNORECASE)
    safe = safe.replace(".", "[.]")
    return safe


def sanitize_csv_cell(value: object) -> object:
    """Neutralize spreadsheet formula injection characters in exported CSV values."""
    if isinstance(value, str) and value.startswith(CSV_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def sanitize_dataframe_for_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of DataFrame with string cells protected against CSV formula injection."""
    out = df.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].map(sanitize_csv_cell)
    return out


def validate_batch_csv(
    file_path: str | Path,
    max_size_bytes: int = MAX_BATCH_FILE_SIZE_BYTES,
    max_rows: int = MAX_BATCH_ROWS,
) -> tuple[bool, str, pd.DataFrame | None]:
    """Validate an uploaded CSV file before batch URL analysis.

    Enforces extension check, file size cap, UTF-8 readability, presence of a
    'url' column (case-insensitive), and row count cap.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return False, "Uploaded file could not be found.", None

    if path.suffix.lower() != ".csv":
        return False, "Invalid file type. Please upload a .csv file.", None

    file_size = path.stat().st_size
    if file_size == 0:
        return False, "Uploaded CSV file is empty.", None

    if file_size > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        return (
            False,
            f"File size ({file_size / (1024 * 1024):.2f} MB) exceeds limit of {max_mb:.1f} MB.",
            None,
        )

    try:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False, "CSV file must be UTF-8 encoded.", None

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as exc:
        return False, f"Failed to parse CSV file safely: {exc}", None

    if df.empty:
        return False, "CSV file contains headers but no data rows.", None

    col_map = {col.strip().lower(): col for col in df.columns}
    if "url" not in col_map:
        return (
            False,
            "CSV must contain a 'url' (or 'URL') column.",
            None,
        )

    if len(df) > max_rows:
        return (
            False,
            f"CSV contains {len(df)} rows, exceeding the maximum allowed {max_rows} rows.",
            None,
        )

    url_col = col_map["url"]
    normalized_df = pd.DataFrame({"url": df[url_col].astype(str).str.strip()})
    return True, f"Validated {len(normalized_df)} rows from CSV.", normalized_df
