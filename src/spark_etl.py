"""Local PySpark & SparkSQL distributed analytics module for PhishGuard AI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.config import CLEANED_PARQUET_PATH, SPARK_SUMMARY_PATH


def create_spark_session(app_name: str = "PhishGuard-AI-Analytics") -> SparkSession:
    """Initialize a CPU-friendly local SparkSession."""
    return (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.driver.memory", "2g")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def run_spark_analytics(
    parquet_path: Path = CLEANED_PARQUET_PATH,
    output_json_path: Path = SPARK_SUMMARY_PATH,
) -> dict[str, Any]:
    """Run distributed DataFrame & SparkSQL aggregations on the cleaned dataset."""
    if not parquet_path.exists():
        raise FileNotFoundError(f"Cleaned Parquet file not found at {parquet_path}")

    spark = create_spark_session()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        try:
            sdf = spark.read.parquet(str(parquet_path))
        except (OSError, RuntimeError, ValueError) as exc:
            # Windows fallback when native Hadoop winutils.exe is absent
            _ = exc
            pdf = pd.read_parquet(parquet_path)
            sdf = spark.createDataFrame(pdf)
        except Exception as exc:
            if "Py4J" not in type(exc).__name__ and "AnalysisException" not in type(exc).__name__:
                raise
            pdf = pd.read_parquet(parquet_path)
            sdf = spark.createDataFrame(pdf)

        # Derive protocol & TLD columns via Spark DataFrame expressions
        sdf = sdf.withColumn(
            "protocol",
            F.when(F.col("is_https") == 1.0, F.lit("HTTPS")).otherwise(F.lit("HTTP")),
        ).withColumn(
            "tld",
            F.lower(F.element_at(F.split(F.col("domain_group"), r"\."), -1)),
        )

        sdf.createOrReplaceTempView("phishing_urls")

        # 1. Class distribution via SparkSQL
        class_rows = spark.sql(
            """
            SELECT
                is_phishing,
                CASE WHEN is_phishing = 1 THEN 'Phishing' ELSE 'Legitimate' END AS class_name,
                COUNT(*) AS url_count,
                ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage
            FROM phishing_urls
            GROUP BY is_phishing
            ORDER BY is_phishing DESC
            """
        ).collect()

        # 2. URL length statistical summary via SparkSQL
        length_rows = spark.sql(
            """
            SELECT
                CASE WHEN is_phishing = 1 THEN 'Phishing' ELSE 'Legitimate' END AS class_name,
                ROUND(MIN(url_length), 2) AS min_len,
                ROUND(AVG(url_length), 2) AS avg_len,
                ROUND(STDDEV(url_length), 2) AS std_len,
                ROUND(PERCENTILE_APPROX(url_length, 0.50), 2) AS p50_len,
                ROUND(PERCENTILE_APPROX(url_length, 0.90), 2) AS p90_len,
                ROUND(MAX(url_length), 2) AS max_len
            FROM phishing_urls
            GROUP BY is_phishing
            ORDER BY is_phishing DESC
            """
        ).collect()

        # 3. Protocol statistics via SparkSQL
        protocol_rows = spark.sql(
            """
            SELECT
                protocol,
                COUNT(*) AS total_urls,
                SUM(CASE WHEN is_phishing = 1 THEN 1 ELSE 0 END) AS phishing_count,
                ROUND(AVG(is_phishing) * 100.0, 2) AS phishing_rate_pct
            FROM phishing_urls
            GROUP BY protocol
            ORDER BY total_urls DESC
            """
        ).collect()

        # 4. Top 10 TLDs & phishing rates
        tld_rows = spark.sql(
            """
            SELECT
                tld,
                COUNT(*) AS total_urls,
                SUM(CASE WHEN is_phishing = 1 THEN 1 ELSE 0 END) AS phishing_count,
                ROUND(AVG(is_phishing) * 100.0, 2) AS phishing_rate_pct
            FROM phishing_urls
            WHERE tld IS NOT NULL AND tld != ''
            GROUP BY tld
            ORDER BY total_urls DESC
            LIMIT 10
            """
        ).collect()

        # 5. Aggregated structural risk indicators
        indicator_rows = spark.sql(
            """
            SELECT
                CASE WHEN has_ip_address = 1.0 THEN 'IP Hostname' ELSE 'Domain Hostname' END AS host_type,
                COUNT(*) AS total_urls,
                ROUND(AVG(is_phishing) * 100.0, 2) AS phishing_rate_pct,
                ROUND(AVG(suspicious_keyword_count), 3) AS avg_keywords,
                ROUND(AVG(url_entropy), 3) AS avg_entropy
            FROM phishing_urls
            GROUP BY has_ip_address
            ORDER BY total_urls DESC
            """
        ).collect()

        def _row_to_dict(row: Any) -> dict[str, Any]:
            return {
                k: float(v) if type(v).__name__ == "Decimal" else v
                for k, v in row.asDict().items()
            }

        summary: dict[str, Any] = {
            "total_records": int(sdf.count()),
            "unique_domains": int(sdf.select("domain_group").distinct().count()),
            "class_distribution": [_row_to_dict(row) for row in class_rows],
            "url_length_stats": [_row_to_dict(row) for row in length_rows],
            "protocol_stats": [_row_to_dict(row) for row in protocol_rows],
            "top_tlds": [_row_to_dict(row) for row in tld_rows],
            "host_type_stats": [_row_to_dict(row) for row in indicator_rows],
        }

        output_json_path.parent.mkdir(parents=True, exist_ok=True)
        output_json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    finally:
        spark.stop()
