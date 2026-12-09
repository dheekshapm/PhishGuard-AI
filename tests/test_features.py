"""Unit tests for shared lexical/structural URL feature extraction."""

from __future__ import annotations

from src.config import FEATURE_COLUMNS
from src.features import (
    extract_domain_group,
    extract_features_batch,
    extract_url_features,
)


def test_feature_keys_match_schema() -> None:
    feats = extract_url_features("https://www.example.com/login?next=dashboard")
    assert list(feats.keys()) == FEATURE_COLUMNS
    assert feats["is_https"] == 1.0
    assert feats["has_ip_address"] == 0.0
    assert feats["suspicious_keyword_count"] >= 1.0
    assert feats["num_query_params"] == 1.0


def test_ip_address_and_obfuscation_features() -> None:
    feats = extract_url_features(
        "http://192.0.2.10:8080/paypal@verify/account%20update%2Flogin%3Fid%3D1"
    )
    assert feats["is_https"] == 0.0
    assert feats["has_ip_address"] == 1.0
    assert feats["has_explicit_port"] == 1.0
    assert feats["has_at_symbol"] == 1.0
    assert feats["percent_encoding_count"] == 4.0
    assert feats["has_unusual_encoding"] == 1.0
    assert feats["suspicious_keyword_count"] >= 3.0


def test_punycode_and_brand_subdomain_detection() -> None:
    feats = extract_url_features("https://paypal.login.xn--p1ai/verify")
    assert feats["has_punycode"] == 1.0
    assert feats["has_brand_in_subdomain"] == 1.0
    assert feats["num_subdomains"] >= 1.0


def test_batch_extraction_matches_single() -> None:
    urls = [
        "https://example.com/",
        "http://bit.ly/3xSample",
    ]
    df = extract_features_batch(urls)
    assert list(df.columns) == FEATURE_COLUMNS
    assert len(df) == 2
    assert df.iloc[1]["is_shortener_domain"] == 1.0
    assert df.iloc[0].to_dict() == extract_url_features(urls[0])


def test_domain_group_extraction() -> None:
    assert extract_domain_group("https://sub.login.example.com/path") == "example.com"
    assert extract_domain_group("http://198.51.100.5/test") == "198.51.100.5"
    assert extract_domain_group("not a valid url") == "invalid"
