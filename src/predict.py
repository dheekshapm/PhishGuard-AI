"""Standalone inference service for PhishGuard AI.

Loads the exported champion model bundle (joblib) and metadata JSON without
requiring a running MLflow server, PySpark cluster, or network access.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.config import (
    FEATURE_COLUMNS,
    MODEL_METADATA_PATH,
    MODEL_PATH,
    RISK_LOW_MAX,
    RISK_MEDIUM_MAX,
    SQLITE_DB_PATH,
)
from src.database import log_batch_prediction_records, log_prediction_record
from src.explain import (
    ModelExplainer,
    evaluate_rule_based_observations,
    generate_security_recommendations,
)
from src.features import (
    extract_domain_group,
    extract_features_batch,
    extract_url_features,
)
from src.security import defang_url, hash_url, validate_url


def assign_risk_level(phishing_probability: float, heuristic_risk_score: float) -> str:
    """Determine overall Low/Medium/High risk tier combining probability and heuristics."""
    if phishing_probability >= RISK_MEDIUM_MAX or (
        phishing_probability >= 0.50 and heuristic_risk_score >= 0.35
    ):
        return "High"
    if phishing_probability < RISK_LOW_MAX and heuristic_risk_score < 0.25:
        return "Low"
    return "Medium"


class PhishGuardPredictor:
    """Cached predictor loading the champion sklearn/XGBoost pipeline and explainer."""

    def __init__(
        self,
        model_path: Path = MODEL_PATH,
        metadata_path: Path = MODEL_METADATA_PATH,
        db_path: Path = SQLITE_DB_PATH,
    ) -> None:
        if not model_path.exists():
            raise FileNotFoundError(
                f"Trained model artifact not found at {model_path}. Run training before inference."
            )
        self.model_path = model_path
        self.metadata_path = metadata_path
        self.db_path = db_path
        self.model = joblib.load(model_path)
        if metadata_path.exists():
            self.metadata: dict[str, Any] = json.loads(
                metadata_path.read_text(encoding="utf-8")
            )
        else:
            self.metadata = {
                "champion_model": type(self.model).__name__,
                "registered_model_version": "local",
                "mlflow_run_id": "local",
                "trained_at": "",
                "feature_columns": FEATURE_COLUMNS,
                "global_feature_importance": [],
            }
        self.feature_columns: list[str] = self.metadata.get(
            "feature_columns", FEATURE_COLUMNS
        )
        self.explainer = ModelExplainer(self.model, self.feature_columns)

    def predict_single(
        self,
        raw_url: str,
        log_to_db: bool = True,
        source_mode: str = "single",
    ) -> dict[str, Any]:
        """Validate, featurize, classify, explain, and optionally log a single URL."""
        validation = validate_url(raw_url)
        if not validation.is_valid:
            return {
                "is_valid": False,
                "error": validation.error or "Invalid URL input.",
                "defanged_url": defang_url(str(raw_url or "")),
            }

        normalized_url = validation.normalized_url
        feats_dict = extract_url_features(normalized_url)
        feats_df = pd.DataFrame([feats_dict], columns=self.feature_columns).astype(float)

        t0 = time.perf_counter()
        phishing_prob = float(self.model.predict_proba(feats_df)[0, 1])
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        predicted_label = "Phishing" if phishing_prob >= 0.5 else "Legitimate"
        rule_eval = evaluate_rule_based_observations(feats_dict)
        heuristic_score = float(rule_eval["heuristic_risk_score"])
        observations = rule_eval["observations"]
        risk_level = assign_risk_level(phishing_prob, heuristic_score)

        local_explanations = self.explainer.explain_instance(
            feats_df,
            global_importances=self.metadata.get("global_feature_importance"),
            top_k=8,
        )
        recommendations = generate_security_recommendations(
            predicted_label=predicted_label,
            risk_level=risk_level,
            observations=observations,
        )

        url_hash = hash_url(normalized_url)
        domain_group = extract_domain_group(normalized_url)

        if log_to_db:
            log_prediction_record(
                {
                    "url_hash": url_hash,
                    "raw_url": normalized_url,
                    "domain_group": domain_group,
                    "url_length": int(feats_dict["url_length"]),
                    "is_https": int(feats_dict["is_https"]),
                    "predicted_label": predicted_label,
                    "phishing_probability": round(phishing_prob, 6),
                    "heuristic_risk_score": heuristic_score,
                    "risk_level": risk_level,
                    "inference_ms": inference_ms,
                    "source_mode": source_mode,
                    "model_name": self.metadata.get("champion_model", "unknown"),
                    "model_version": str(
                        self.metadata.get("registered_model_version", "1")
                    ),
                    "mlflow_run_id": self.metadata.get("mlflow_run_id", "local"),
                    "trained_at": self.metadata.get("trained_at", ""),
                },
                db_path=self.db_path,
            )

        return {
            "is_valid": True,
            "defanged_url": defang_url(normalized_url),
            "url_hash": url_hash,
            "domain_group": domain_group,
            "scheme": validation.scheme,
            "predicted_label": predicted_label,
            "phishing_probability": round(phishing_prob, 4),
            "legitimate_probability": round(1.0 - phishing_prob, 4),
            "heuristic_risk_score": heuristic_score,
            "risk_level": risk_level,
            "inference_ms": inference_ms,
            "explanation_method": self.explainer.explanation_method,
            "local_explanations": local_explanations,
            "rule_observations": observations,
            "recommendations": recommendations,
            "features": feats_dict,
            "model_info": {
                "model_name": self.metadata.get("champion_model"),
                "model_version": self.metadata.get("registered_model_version"),
                "alias": self.metadata.get("champion_alias", "champion"),
            },
        }

    def predict_batch(
        self,
        urls: list[str],
        log_to_db: bool = True,
    ) -> list[dict[str, Any]]:
        """Analyze a list of URLs using vectorized model inference for valid inputs."""
        results: list[dict[str, Any] | None] = [None] * len(urls)
        valid_indices: list[int] = []
        valid_urls: list[str] = []

        for idx, raw_url in enumerate(urls):
            val = validate_url(raw_url)
            if not val.is_valid:
                results[idx] = {
                    "defanged_url": defang_url(str(raw_url or "")),
                    "domain_group": "invalid",
                    "predicted_label": "Invalid URL",
                    "phishing_probability": None,
                    "heuristic_risk_score": None,
                    "risk_level": "Invalid",
                    "status": val.error or "Invalid URL",
                }
            else:
                valid_indices.append(idx)
                valid_urls.append(val.normalized_url)

        if valid_urls:
            feats_df = extract_features_batch(valid_urls)[self.feature_columns].astype(float)
            t0 = time.perf_counter()
            probs = self.model.predict_proba(feats_df)[:, 1]
            total_ms = (time.perf_counter() - t0) * 1000.0
            per_item_ms = round(total_ms / max(len(valid_urls), 1), 3)

            db_records: list[dict[str, Any]] = []
            for local_i, orig_idx in enumerate(valid_indices):
                norm_url = valid_urls[local_i]
                prob = float(probs[local_i])
                feat_row = feats_df.iloc[local_i].to_dict()
                rule_eval = evaluate_rule_based_observations(feat_row)
                heuristic_score = float(rule_eval["heuristic_risk_score"])
                risk_level = assign_risk_level(prob, heuristic_score)
                predicted_label = "Phishing" if prob >= 0.5 else "Legitimate"
                domain_group = extract_domain_group(norm_url)
                url_hash = hash_url(norm_url)

                key_flags = ", ".join(
                    obs["indicator"]
                    for obs in rule_eval["observations"]
                    if obs["severity"] in {"High", "Medium"}
                ) or "None"

                results[orig_idx] = {
                    "defanged_url": defang_url(norm_url),
                    "domain_group": domain_group,
                    "predicted_label": predicted_label,
                    "phishing_probability": round(prob, 4),
                    "heuristic_risk_score": heuristic_score,
                    "risk_level": risk_level,
                    "key_indicators": key_flags,
                    "status": "OK",
                }

                db_records.append(
                    {
                        "url_hash": url_hash,
                        "raw_url": norm_url,
                        "domain_group": domain_group,
                        "url_length": int(feat_row["url_length"]),
                        "is_https": int(feat_row["is_https"]),
                        "predicted_label": predicted_label,
                        "phishing_probability": round(prob, 6),
                        "heuristic_risk_score": heuristic_score,
                        "risk_level": risk_level,
                        "inference_ms": per_item_ms,
                        "source_mode": "batch",
                        "model_name": self.metadata.get("champion_model", "unknown"),
                        "model_version": str(
                            self.metadata.get("registered_model_version", "1")
                        ),
                        "mlflow_run_id": self.metadata.get("mlflow_run_id", "local"),
                        "trained_at": self.metadata.get("trained_at", ""),
                    }
                )

            if log_to_db:
                log_batch_prediction_records(db_records, db_path=self.db_path)

        return [r for r in results if r is not None]
