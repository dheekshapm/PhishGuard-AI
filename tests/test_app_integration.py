"""Integration tests for Gradio UI handlers, batch CSV workflow, and performance."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

import app as app_module
from src.etl import run_etl_pipeline
from src.predict import PhishGuardPredictor
from src.train import run_training_pipeline


def test_app_handlers_and_latency(tmp_path: Path, monkeypatch) -> None:
    # Build mini dataset, train model, and wire isolated SQLite DB
    rows = []
    for i in range(30):
        rows.append({"URL": f"https://safe-{i}.org/home", "label": 1})
        rows.append({"URL": f"https://portal-{i}.edu/docs", "label": 1})
        rows.append({"URL": f"http://192.0.2.{i % 200}/paypal-login?id={i}", "label": 0})
        rows.append({"URL": f"http://verify-{i}.net/account/login%20update", "label": 0})

    raw_csv = tmp_path / "mini.csv"
    pd.DataFrame(rows).to_csv(raw_csv, index=False)
    proc_dir = tmp_path / "proc"
    run_etl_pipeline(raw_csv, output_dir=proc_dir, sqlite_db_path=tmp_path / "etl.db")

    model_path = tmp_path / "champion.joblib"
    meta_path = tmp_path / "meta.json"
    comp_path = tmp_path / "comp.json"
    run_training_pipeline(
        train_path=proc_dir / "train.parquet",
        val_path=proc_dir / "val.parquet",
        test_path=proc_dir / "test.parquet",
        tracking_uri=f"sqlite:///{(tmp_path / 'mlruns.db').as_posix()}",
        experiment_name="App-Integration-Test",
        model_output_path=model_path,
        metadata_output_path=meta_path,
        comparison_output_path=comp_path,
        assets_dir=tmp_path / "assets",
        register_model=False,
    )

    app_db = tmp_path / "app.db"
    predictor = PhishGuardPredictor(
        model_path=model_path, metadata_path=meta_path, db_path=app_db
    )
    monkeypatch.setattr(app_module, "SQLITE_DB_PATH", app_db)

    # Single scan handler
    t0 = time.perf_counter()
    card_html, _, exp_df, obs_df, recs_md = app_module.scan_single_url(
        "http://192.0.2.45/paypal-login/verify", predictor
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert "Defanged Target" in card_html
    assert "hxxp://" in card_html
    assert not exp_df.empty
    assert not obs_df.empty
    assert "Defensive Security Recommendations" in recs_md
    assert elapsed_ms < 5000.0

    # Batch CSV handler
    batch_csv = tmp_path / "batch.csv"
    pd.DataFrame(
        {
            "url": [
                "https://example.org/",
                "http://192.0.2.10/login",
                "javascript:alert(1)",
            ]
        }
    ).to_csv(batch_csv, index=False)
    status_md, res_df, _, _, export_path = app_module.analyze_batch_csv(
        str(batch_csv), predictor
    )
    assert "Analyzed **3** rows" in status_md
    assert len(res_df) == 3
    assert export_path is not None and Path(export_path).exists()

    # Dashboard refresh reflects real logged records (2 valid batch + 1 single = 3)
    kpi_html, _, _, hist_df = app_module.refresh_dashboard()
    assert "Total URLs Analyzed" in kpi_html
    assert len(hist_df) == 3
