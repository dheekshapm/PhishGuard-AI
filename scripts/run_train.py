"""CLI entrypoint to run Phase 2: ML training, MLflow tracking, and champion export."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import MLFLOW_EXPERIMENT_NAME, MLFLOW_TRACKING_URI  # noqa: E402
from src.train import run_training_pipeline  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Train PhishGuard AI models with MLflow.")
    parser.add_argument("--tracking-uri", default=MLFLOW_TRACKING_URI)
    parser.add_argument("--experiment-name", default=MLFLOW_EXPERIMENT_NAME)
    args = parser.parse_args()

    metadata = run_training_pipeline(
        tracking_uri=args.tracking_uri,
        experiment_name=args.experiment_name,
    )
    print(f"Champion Model: {metadata['champion_model']} (Registry v{metadata['registered_model_version']}, @champion)")
    print("Validation Metrics:")
    print(json.dumps(metadata["champion_validation_metrics"], indent=2))
    print("Untouched Test Metrics:")
    print(json.dumps(metadata["champion_test_metrics"], indent=2))


if __name__ == "__main__":
    main()
