"""Explainable AI (XAI) & rule-based security observation engine for PhishGuard AI.

Clearly distinguishes:
1. Actual ML model feature contributions (SHAP values or linear model attributions).
2. Independent deterministic cybersecurity heuristics and defensive recommendations.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
import shap

from src.config import FEATURE_COLUMNS, FEATURE_DESCRIPTIONS

logger = logging.getLogger(__name__)


class ModelExplainer:
    """Computes local SHAP feature attributions when compatible with the fitted model."""

    def __init__(self, model: Any, feature_columns: list[str] = FEATURE_COLUMNS) -> None:
        self.model = model
        self.feature_columns = list(feature_columns)
        self._explainer: Any = None
        self._mode: str = "unavailable"
        self._init_explainer()

    def _init_explainer(self) -> None:
        estimator = self.model
        if hasattr(self.model, "named_steps"):
            estimator = list(self.model.named_steps.values())[-1]

        model_type = type(estimator).__name__
        try:
            if model_type in {
                "XGBClassifier",
                "RandomForestClassifier",
                "DecisionTreeClassifier",
            }:
                self._explainer = shap.TreeExplainer(estimator)
                self._mode = f"SHAP TreeExplainer ({model_type})"
            elif hasattr(estimator, "coef_"):
                self._mode = f"Linear Coefficient Attribution ({model_type})"
            else:
                self._mode = f"Global Importance Fallback ({model_type})"
        except (ValueError, TypeError, RuntimeError, AttributeError) as exc:
            logger.debug("SHAP explainer initialization fallback for %s: %s", model_type, exc)
            self._explainer = None
            self._mode = f"Global Importance Fallback ({model_type})"

    @property
    def explanation_method(self) -> str:
        return self._mode

    def explain_instance(
        self,
        features_df: pd.DataFrame,
        global_importances: list[tuple[str, float]] | None = None,
        top_k: int = 8,
    ) -> list[dict[str, Any]]:
        """Return top_k local feature contributions toward phishing prediction."""
        X_row = features_df[self.feature_columns].astype(float)

        if self._explainer is not None:
            try:
                shap_vals = self._explainer.shap_values(X_row)
                if isinstance(shap_vals, list):
                    # Binary tree classifiers in some SHAP versions return [class0, class1]
                    contrib = np.asarray(shap_vals[1], dtype=float).ravel()
                else:
                    arr = np.asarray(shap_vals, dtype=float)
                    if arr.ndim == 3:
                        contrib = arr[0, :, 1]
                    else:
                        contrib = arr.ravel()

                if len(contrib) == len(self.feature_columns):
                    return self._format_contributions(X_row.iloc[0], contrib, top_k)
            except (ValueError, TypeError, RuntimeError, IndexError) as exc:
                logger.debug("Local SHAP computation fallback triggered: %s", exc)

        # Linear pipeline fallback
        if hasattr(self.model, "named_steps") and "scaler" in self.model.named_steps:
            clf = list(self.model.named_steps.values())[-1]
            if hasattr(clf, "coef_"):
                x_scaled = self.model.named_steps["scaler"].transform(X_row)
                contrib = (x_scaled[0] * np.asarray(clf.coef_, dtype=float).ravel())
                return self._format_contributions(X_row.iloc[0], contrib, top_k)

        # Final deterministic fallback using global feature importance
        imp_map = dict(global_importances or [])
        fallback_contrib = np.array(
            [float(imp_map.get(col, 0.0)) for col in self.feature_columns], dtype=float
        )
        return self._format_contributions(X_row.iloc[0], fallback_contrib, top_k)

    def _format_contributions(
        self, row: pd.Series, contrib: np.ndarray, top_k: int
    ) -> list[dict[str, Any]]:
        items = []
        for idx, col in enumerate(self.feature_columns):
            val = float(row[col])
            score = float(contrib[idx])
            direction = (
                "Increases phishing score"
                if score > 0
                else ("Reduces phishing score" if score < 0 else "Neutral")
            )
            items.append(
                {
                    "feature": col,
                    "value": round(val, 4),
                    "contribution": round(score, 4),
                    "abs_contribution": abs(score),
                    "direction": direction,
                    "description": FEATURE_DESCRIPTIONS.get(col, ""),
                }
            )
        items.sort(key=lambda d: d["abs_contribution"], reverse=True)
        return items[:top_k]


def evaluate_rule_based_observations(features: dict[str, float]) -> dict[str, Any]:
    """Compute independent rule-based URL security observations & heuristic score.

    This is explicitly separate from the ML model's predicted probability.
    """
    observations: list[dict[str, str]] = []
    heuristic_points = 0.0

    if features.get("has_ip_address", 0.0) == 1.0:
        heuristic_points += 0.25
        observations.append(
            {
                "severity": "High",
                "indicator": "IP Address Hostname",
                "detail": "URL uses a raw IP literal instead of a registered domain name.",
            }
        )

    if features.get("has_at_symbol", 0.0) == 1.0:
        heuristic_points += 0.22
        observations.append(
            {
                "severity": "High",
                "indicator": "'@' Symbol Obfuscation",
                "detail": "URL contains '@', which can obscure the true destination host.",
            }
        )

    if features.get("has_punycode", 0.0) == 1.0:
        heuristic_points += 0.18
        observations.append(
            {
                "severity": "Medium",
                "indicator": "IDN Punycode (xn--)",
                "detail": "Hostname contains punycode, which can be abused in homograph lookalike attacks.",
            }
        )

    if features.get("has_brand_in_subdomain", 0.0) == 1.0:
        heuristic_points += 0.20
        observations.append(
            {
                "severity": "High",
                "indicator": "Off-Domain Brand Token",
                "detail": "A well-known brand name appears in the subdomain or path rather than the registered domain.",
            }
        )

    kw_count = features.get("suspicious_keyword_count", 0.0)
    if kw_count >= 2:
        heuristic_points += min(0.20, 0.07 * kw_count)
        observations.append(
            {
                "severity": "Medium",
                "indicator": f"Credential/Urgency Keywords ({int(kw_count)})",
                "detail": "Multiple phishing-associated keywords (e.g., login, verify, update, account) appear in the URL.",
            }
        )
    elif kw_count == 1:
        heuristic_points += 0.05
        observations.append(
            {
                "severity": "Low",
                "indicator": "Authentication Keyword Present",
                "detail": "URL contains a common login/account keyword; verify domain ownership independently.",
            }
        )

    if features.get("has_unusual_encoding", 0.0) == 1.0:
        heuristic_points += 0.12
        observations.append(
            {
                "severity": "Medium",
                "indicator": "Unusual URL Encoding / Path Pattern",
                "detail": "Contains heavy percent-encoding or double slashes inside the path.",
            }
        )

    if features.get("is_shortener_domain", 0.0) == 1.0:
        heuristic_points += 0.12
        observations.append(
            {
                "severity": "Medium",
                "indicator": "URL Shortener Domain",
                "detail": "Shortened URLs hide the final destination host until redirection.",
            }
        )

    if features.get("num_subdomains", 0.0) >= 3:
        heuristic_points += 0.10
        observations.append(
            {
                "severity": "Medium",
                "indicator": f"Deep Subdomain Nesting ({int(features['num_subdomains'])})",
                "detail": "Excessive subdomain levels are frequently used to mimic trusted hierarchies.",
            }
        )

    if features.get("url_length", 0.0) >= 90:
        heuristic_points += 0.08
        observations.append(
            {
                "severity": "Low",
                "indicator": f"Long URL ({int(features['url_length'])} chars)",
                "detail": "Unusually long URLs can conceal misleading parameters or redirect targets.",
            }
        )

    if features.get("has_explicit_port", 0.0) == 1.0:
        heuristic_points += 0.08
        observations.append(
            {
                "severity": "Medium",
                "indicator": "Explicit Non-Default Port",
                "detail": "URL specifies an explicit port number, uncommon for standard consumer web apps.",
            }
        )

    if features.get("is_https", 0.0) == 0.0:
        heuristic_points += 0.10
        observations.append(
            {
                "severity": "Medium",
                "indicator": "Unencrypted HTTP Scheme",
                "detail": "Uses http:// without TLS encryption. Never enter credentials on unencrypted pages.",
            }
        )
    else:
        observations.append(
            {
                "severity": "Info",
                "indicator": "HTTPS Scheme Present (Caveat)",
                "detail": "URL uses HTTPS for transport encryption, but HTTPS alone does NOT guarantee legitimacy—many phishing sites use valid TLS certificates.",
            }
        )

    heuristic_score = round(min(1.0, heuristic_points), 4)
    return {
        "heuristic_risk_score": heuristic_score,
        "observations": observations,
    }


def generate_security_recommendations(
    predicted_label: str,
    risk_level: str,
    observations: list[dict[str, str]],
) -> list[str]:
    """Produce actionable defensive guidance without claiming absolute safety guarantees."""
    recs: list[str] = []
    if risk_level == "High" or predicted_label == "Phishing":
        recs.extend(
            [
                "Do NOT open this link, enter credentials, or download attachments from it.",
                "Navigate to the organization's official website manually via a trusted bookmark or search.",
                "If received by email/SMS, report the message to your IT security or SOC team.",
            ]
        )
    elif risk_level == "Medium":
        recs.extend(
            [
                "Exercise caution: verify the exact registered domain name before interacting.",
                "Avoid entering passwords or payment details unless verified via an independent channel.",
            ]
        )
    else:
        recs.extend(
            [
                "Lexical risk indicators are low, but static URL analysis cannot inspect live webpage content.",
                "Always confirm the domain spelling and sender authenticity before submitting sensitive data.",
            ]
        )

    indicators = {obs["indicator"] for obs in observations}
    if "URL Shortener Domain" in indicators:
        recs.append("Inspect shortened URLs using a safe URL expander tool before trusting the target.")
    if "Unencrypted HTTP Scheme" in indicators:
        recs.append("Never transmit passwords or personal data over unencrypted http:// connections.")
    return recs
