"""Shared lexical and structural URL feature extraction module.

All features are computed purely from URL strings using Python standard libraries
without ever resolving DNS, connecting to hosts, or fetching webpage content.
This guarantees identical feature extraction between offline training and live inference.
"""

from __future__ import annotations

import ipaddress
import math
import re
from collections import Counter
from collections.abc import Iterable
from urllib.parse import parse_qs, urlsplit

import pandas as pd

from src.config import FEATURE_COLUMNS

PERCENT_ENCODING_RE = re.compile(r"%[0-9a-fA-F]{2}")

SUSPICIOUS_KEYWORDS: tuple[str, ...] = (
    "login",
    "signin",
    "sign-in",
    "verify",
    "verification",
    "update",
    "secure",
    "account",
    "banking",
    "confirm",
    "password",
    "credential",
    "wallet",
    "paypal",
    "appleid",
    "microsoft",
    "support",
    "billing",
    "invoice",
    "urgent",
    "suspended",
    "unlock",
    "webscr",
    "recover",
    "security",
)

SHORTENER_DOMAINS: frozenset[str] = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "cutt.ly",
        "rb.gy",
        "shorturl.at",
        "tiny.cc",
        "lnkd.in",
    }
)

BRAND_TOKENS: tuple[str, ...] = (
    "paypal",
    "microsoft",
    "apple",
    "google",
    "amazon",
    "netflix",
    "chase",
    "bankofamerica",
    "wellsfargo",
    "citibank",
    "facebook",
    "instagram",
    "linkedin",
    "dropbox",
    "dhl",
    "fedex",
)

SPECIAL_CHAR_SET: frozenset[str] = frozenset("?=&%@!$*+,;#~")


def shannon_entropy(text: str) -> float:
    """Compute Shannon character entropy in bits per character."""
    if not text:
        return 0.0
    length = len(text)
    counts = Counter(text)
    entropy = 0.0
    for count in counts.values():
        prob = count / length
        entropy -= prob * math.log2(prob)
    return round(entropy, 6)


def _is_ip_hostname(hostname: str) -> bool:
    """Return True if hostname is an IPv4 or IPv6 literal."""
    if not hostname:
        return False
    clean = hostname.strip("[]")
    try:
        ipaddress.ip_address(clean)
        return True
    except ValueError:
        return False


def _registered_domain_guess(hostname: str) -> str:
    """Approximate registered domain (e.g., sub.login.example.com -> example.com)."""
    if not hostname or _is_ip_hostname(hostname):
        return hostname
    parts = [p for p in hostname.split(".") if p]
    if len(parts) <= 2:
        return hostname
    return ".".join(parts[-2:])


def extract_domain_group(url: str) -> str:
    """Extract normalized registered-domain group key for leakage-free splitting."""
    if not isinstance(url, str) or not url.strip():
        return "invalid"
    try:
        parsed = urlsplit(url.strip())
        hostname = (parsed.hostname or "").lower()
    except ValueError:
        return "invalid"
    if not hostname:
        return "invalid"
    return _registered_domain_guess(hostname)


def extract_url_features(url: str) -> dict[str, float]:
    """Extract lexical and structural features from a single URL string.

    Args:
        url: Validated URL string.

    Returns:
        Dictionary keyed by FEATURE_COLUMNS in deterministic order.
    """
    url_str = url.strip() if isinstance(url, str) else ""
    url_lower = url_str.lower()

    try:
        parsed = urlsplit(url_str)
        scheme = parsed.scheme.lower()
        hostname = (parsed.hostname or "").lower()
        path = parsed.path or ""
        query = parsed.query or ""
        try:
            has_explicit_port = 1.0 if parsed.port is not None else 0.0
        except ValueError:
            has_explicit_port = 1.0
    except ValueError:
        scheme = ""
        hostname = ""
        path = ""
        query = ""
        has_explicit_port = 0.0

    url_len = len(url_str)
    host_len = len(hostname)
    path_len = len(path)
    query_len = len(query)

    num_dots = url_str.count(".")
    num_hyphens = url_str.count("-")
    num_underscores = url_str.count("_")
    num_slashes = url_str.count("/")
    num_digits = sum(1 for ch in url_str if ch.isdigit())
    num_alpha = sum(1 for ch in url_str if ch.isalpha())
    num_special_chars = sum(1 for ch in url_str if ch in SPECIAL_CHAR_SET)

    is_ip = _is_ip_hostname(hostname)
    host_parts = [p for p in hostname.split(".") if p] if hostname and not is_ip else []
    num_subdomains = float(max(0, len(host_parts) - 2)) if host_parts else 0.0
    tld_length = float(len(host_parts[-1])) if host_parts else 0.0

    query_params = parse_qs(query, keep_blank_values=True) if query else {}
    num_query_params = float(sum(len(v) for v in query_params.values()))

    is_https = 1.0 if scheme == "https" else 0.0
    suspicious_keyword_count = float(
        sum(1 for kw in SUSPICIOUS_KEYWORDS if kw in url_lower)
    )

    percent_encoding_count = float(len(PERCENT_ENCODING_RE.findall(url_str)))
    has_at_symbol = 1.0 if "@" in url_str else 0.0
    has_punycode = 1.0 if "xn--" in hostname else 0.0
    has_double_slash_path = "//" in path
    has_unusual_encoding = (
        1.0
        if (
            percent_encoding_count >= 3
            or has_at_symbol == 1.0
            or has_punycode == 1.0
            or has_double_slash_path
        )
        else 0.0
    )

    url_entropy = shannon_entropy(url_str)
    hostname_entropy = shannon_entropy(hostname)
    digit_ratio = round(num_digits / max(url_len, 1), 6)
    alpha_ratio = round(num_alpha / max(url_len, 1), 6)

    is_shortener = 1.0 if hostname in SHORTENER_DOMAINS else 0.0

    reg_domain = _registered_domain_guess(hostname)
    subdomain_prefix = (
        hostname[: -len(reg_domain)].strip(".")
        if reg_domain and hostname.endswith(reg_domain)
        else ""
    )
    off_domain_text = f"{subdomain_prefix} {path.lower()} {query.lower()}"
    has_brand_in_subdomain = (
        1.0
        if any(
            brand in off_domain_text and brand not in reg_domain
            for brand in BRAND_TOKENS
        )
        else 0.0
    )

    feature_map: dict[str, float] = {
        "url_length": float(url_len),
        "hostname_length": float(host_len),
        "path_length": float(path_len),
        "query_length": float(query_len),
        "num_dots": float(num_dots),
        "num_hyphens": float(num_hyphens),
        "num_underscores": float(num_underscores),
        "num_slashes": float(num_slashes),
        "num_digits": float(num_digits),
        "num_subdomains": float(num_subdomains),
        "num_special_chars": float(num_special_chars),
        "num_query_params": float(num_query_params),
        "has_ip_address": 1.0 if is_ip else 0.0,
        "is_https": is_https,
        "suspicious_keyword_count": suspicious_keyword_count,
        "percent_encoding_count": percent_encoding_count,
        "has_unusual_encoding": has_unusual_encoding,
        "has_at_symbol": has_at_symbol,
        "has_punycode": has_punycode,
        "has_explicit_port": has_explicit_port,
        "url_entropy": url_entropy,
        "hostname_entropy": hostname_entropy,
        "digit_ratio": digit_ratio,
        "alpha_ratio": alpha_ratio,
        "tld_length": tld_length,
        "is_shortener_domain": is_shortener,
        "has_brand_in_subdomain": has_brand_in_subdomain,
    }
    return {col: feature_map[col] for col in FEATURE_COLUMNS}


def extract_features_batch(urls: Iterable[str]) -> pd.DataFrame:
    """Extract feature matrix DataFrame for an iterable of URLs."""
    rows = [extract_url_features(u) for u in urls]
    return pd.DataFrame(rows, columns=FEATURE_COLUMNS)
