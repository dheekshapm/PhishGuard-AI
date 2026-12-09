"""Unit tests for rule-based security observations and recommendations."""

from __future__ import annotations

from src.explain import (
    evaluate_rule_based_observations,
    generate_security_recommendations,
)
from src.features import extract_url_features


def test_rule_observations_flag_https_caveat_and_ip_lure() -> None:
    https_feats = extract_url_features("https://example.org/")
    res_https = evaluate_rule_based_observations(https_feats)
    indicators_https = {obs["indicator"] for obs in res_https["observations"]}
    assert "HTTPS Scheme Present (Caveat)" in indicators_https

    phish_feats = extract_url_features("http://192.0.2.9/paypal/login/verify")
    res_phish = evaluate_rule_based_observations(phish_feats)
    indicators_phish = {obs["indicator"] for obs in res_phish["observations"]}
    assert "IP Address Hostname" in indicators_phish
    assert "Unencrypted HTTP Scheme" in indicators_phish
    assert res_phish["heuristic_risk_score"] > res_https["heuristic_risk_score"]

    recs = generate_security_recommendations("Phishing", "High", res_phish["observations"])
    assert any("Do NOT open" in r for r in recs)
