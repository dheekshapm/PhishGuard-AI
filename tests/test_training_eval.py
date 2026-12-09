"""Unit & integration tests for ML training, evaluation, MLflow logging, and inference."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.etl import run_etl_pipeline
from src.predict import PhishGuardPredictor
from src.train import run_training_pipeline


def _create_synthetic_splits(tmp_path: Path) -> tuple[Path, Path, Path]:
    rows = []
    for i in range(40):
        rows.append({"URL": f"https://company-{i}.org/about", "label": 1})
        rows.append({"URL": f"https://docs-{i}.edu/reference", "label": 1})
        rows.append(
            {
                "URL": f"http://192.0.2.{i % 250}/paypal-login-verify?id={i}&update=1",
                "label": 0,
            }
        )
        rows.append(
            {
                "URL": f"http://secure-login-{i}.net/account/confirm%20password",
                "label": 0,
            }
        )
    raw_csv = tmp_path / "raw.csv"
    pd.DataFrame(rows).to_csv(raw_csv, index=False)

    proc_dir = tmp_path / "processed"
    run_etl_pipeline(
        raw_csv_path=raw_csv,
        output_dir=proc_dir,
        sqlite_db_path=tmp_path / "etl.db",
    )
    return proc_dir / "train.parquet", proc_dir / "val.parquet", proc_dir / "test.parquet"


def test_training_and_prediction_end_to_end(tmp_path: Path) -> None:
    train_p, val_p, test_p = _create_synthetic_splits(tmp_path)
    tracking_uri = f"sqlite:///{(tmp_path / 'mlruns.db').as_posix()}"
    model_path = tmp_path / "models" / "champion.joblib"
    meta_path = tmp_path / "models" / "meta.json"
    comp_path = tmp_path / "models" / "comp.json"

    meta = run_training_pipeline(
        train_path=train_p,
        val_path=val_p,
        test_path=test_p,
        tracking_uri=tracking_uri,
        experiment_name="Test-Experiment",
        registered_model_name="TestChampion",
        model_output_path=model_path,
        metadata_output_path=meta_path,
        comparison_output_path=comp_path,
        assets_dir=tmp_path / "assets",
        register_model=True,
    )

    assert model_path.exists()
    assert meta_path.exists()
    assert comp_path.exists()
    assert meta["registered_model_version"] == "1"

    comp = json.loads(comp_path.read_text(encoding="utf-8"))
    assert len(comp["models"]) == 5

    # Verify standalone predictor works without MLflow server
    predictor = PhishGuardPredictor(
        model_path=model_path,
        metadata_path=meta_path,
        db_path=tmp_path / "app.db",
    )
    res_phish = predictor.predict_single(
        "http://192.0.2.50/paypal-login/verify?account=1"
    )
    assert res_phish["is_valid"] is True
    assert res_phish["predicted_label"] in {"Phishing", "Legitimate"}
    assert 0.0 <= res_phish["phishing_probability"] <= 1.0
    assert len(res_phish["local_explanations"]) > 0

    res_bad = predictor.predict_single("javascript:alert(1)")
    assert res_bad["is_valid"] is False

    batch_res = predictor.predict_batch(
        [
            "https://example.org/home",
            "http://192.0.2.50/login/verify",
            "not-a-valid-url",
        ]
    )
    assert len(batch_res) == 3
    assert batch_res[2]["predicted_label"] == "Invalid URL"
