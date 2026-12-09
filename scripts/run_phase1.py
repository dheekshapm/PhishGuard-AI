"""CLI entrypoint to execute Phase 1: Dataset download, ETL, and PySpark analytics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_loader import download_phiusiil_dataset  # noqa: E402
from src.etl import run_etl_pipeline  # noqa: E402
from src.spark_etl import run_spark_analytics  # noqa: E402


def main() -> None:
    print("[1/3] Downloading / verifying official UCI PhiUSIIL dataset...")
    csv_path = download_phiusiil_dataset()
    print(f"      Dataset ready at: {csv_path}")

    print("[2/3] Running reproducible ETL pipeline...")
    etl_report = run_etl_pipeline(raw_csv_path=csv_path)
    print("      ETL Validation Summary:")
    print(json.dumps(etl_report["counts"], indent=2))
    print("      Split Summary:")
    print(json.dumps(etl_report["splits"], indent=2))

    print("[3/3] Running local PySpark & SparkSQL analytics...")
    spark_summary = run_spark_analytics()
    print("      PySpark Analytics Summary:")
    print(json.dumps(spark_summary, indent=2))


if __name__ == "__main__":
    main()
