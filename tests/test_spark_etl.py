"""Integration test for local PySpark & SparkSQL analytics module."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.features import extract_domain_group, extract_features_batch
from src.spark_etl import run_spark_analytics


def test_spark_analytics_generates_summary(tmp_path: Path) -> None:
    urls = [
        "https://docs.example.org/guide",
        "https://shop.example.com/catalog",
        "http://192.0.2.5/login/verify",
        "http://login-update.example.net/account",
    ]
    labels = [0, 0, 1, 1]
    feats = extract_features_batch(urls)
    df = pd.concat(
        [
            pd.DataFrame(
                {
                    "url": urls,
                    "domain_group": [extract_domain_group(u) for u in urls],
                    "is_phishing": labels,
                }
            ),
            feats,
        ],
        axis=1,
    )

    parquet_path = tmp_path / "cleaned.parquet"
    out_json = tmp_path / "spark_analytics.json"
    df.to_parquet(parquet_path, index=False)

    summary = run_spark_analytics(parquet_path=parquet_path, output_json_path=out_json)

    assert out_json.exists()
    assert summary["total_records"] == 4
    assert len(summary["class_distribution"]) == 2
    assert len(summary["protocol_stats"]) == 2
    assert len(summary["url_length_stats"]) == 2
    assert len(summary["host_type_stats"]) == 2
