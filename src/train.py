"""Model training, lightweight tuning, MLflow tracking, and Model Registry pipeline."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RandomizedSearchCV, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from src.config import (
    ASSETS_DIR,
    FEATURE_COLUMNS,
    MLFLOW_EXPERIMENT_NAME,
    MLFLOW_REGISTERED_MODEL_NAME,
    MLFLOW_TRACKING_URI,
    MODEL_COMPARISON_PATH,
    MODEL_METADATA_PATH,
    MODEL_PATH,
    MODELS_DIR,
    RANDOM_STATE,
    TEST_PARQUET_PATH,
    TRAIN_PARQUET_PATH,
    VAL_PARQUET_PATH,
    VALIDATION_REPORT_PATH,
    ensure_directories,
)
from src.evaluate import (
    evaluate_binary_classifier,
    extract_feature_importance,
    save_calibration_plot,
    save_confusion_matrix_plot,
    save_feature_importance_plot,
    save_roc_curve_plot,
)


def _load_dataset_version_tag(report_path: Path = VALIDATION_REPORT_PATH) -> str:
    if report_path.exists():
        data = json.loads(report_path.read_text(encoding="utf-8"))
        return str(data.get("dataset", {}).get("sha256", "unknown"))[:16]
    return "unknown"


def _build_candidate_trainers(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    random_state: int = RANDOM_STATE,
) -> list[tuple[str, Any, dict[str, Any], float]]:
    """Train all 5 CPU-friendly models (with lightweight tuning on RF and XGBoost)."""
    results: list[tuple[str, Any, dict[str, Any], float]] = []
    cv_splitter = StratifiedGroupKFold(n_splits=3)

    # 1. Logistic Regression
    t0 = time.perf_counter()
    lr_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, C=1.0, random_state=random_state)),
        ]
    )
    lr_pipe.fit(X_train, y_train)
    results.append(
        ("LogisticRegression", lr_pipe, {"C": 1.0, "max_iter": 1000, "scaler": "StandardScaler"}, time.perf_counter() - t0)
    )

    # 2. Decision Tree
    t0 = time.perf_counter()
    dt_clf = DecisionTreeClassifier(
        max_depth=14, min_samples_leaf=5, random_state=random_state
    )
    dt_clf.fit(X_train, y_train)
    results.append(
        ("DecisionTree", dt_clf, {"max_depth": 14, "min_samples_leaf": 5}, time.perf_counter() - t0)
    )

    # 3. Random Forest (lightweight RandomizedSearchCV)
    t0 = time.perf_counter()
    rf_base = RandomForestClassifier(n_jobs=-1, random_state=random_state)
    rf_search = RandomizedSearchCV(
        estimator=rf_base,
        param_distributions={
            "n_estimators": [80, 120, 160],
            "max_depth": [12, 18, 24],
            "min_samples_split": [2, 5, 10],
            "min_samples_leaf": [1, 2, 4],
        },
        n_iter=4,
        scoring="f1",
        cv=cv_splitter,
        random_state=random_state,
        n_jobs=-1,
    )
    rf_search.fit(X_train, y_train, groups=groups_train)
    results.append(
        ("RandomForest", rf_search.best_estimator_, dict(rf_search.best_params_), time.perf_counter() - t0)
    )

    # 4. CPU-friendly Support Vector Machine (LinearSVC + Sigmoid Probability Calibration)
    t0 = time.perf_counter()
    svm_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                CalibratedClassifierCV(
                    estimator=LinearSVC(C=1.0, max_iter=4000, random_state=random_state),
                    cv=3,
                    method="sigmoid",
                ),
            ),
        ]
    )
    svm_pipe.fit(X_train, y_train)
    results.append(
        (
            "LinearSVM_Calibrated",
            svm_pipe,
            {"base_estimator": "LinearSVC", "C": 1.0, "calibration": "sigmoid_cv3"},
            time.perf_counter() - t0,
        )
    )

    # 5. XGBoost (lightweight RandomizedSearchCV with hist tree method for CPU speed)
    t0 = time.perf_counter()
    xgb_base = XGBClassifier(
        tree_method="hist",
        eval_metric="logloss",
        n_jobs=-1,
        random_state=random_state,
    )
    xgb_search = RandomizedSearchCV(
        estimator=xgb_base,
        param_distributions={
            "n_estimators": [100, 150, 200],
            "max_depth": [4, 6, 8],
            "learning_rate": [0.05, 0.10, 0.15],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
        },
        n_iter=5,
        scoring="f1",
        cv=cv_splitter,
        random_state=random_state,
        n_jobs=-1,
    )
    xgb_search.fit(X_train, y_train, groups=groups_train)
    results.append(
        ("XGBoost", xgb_search.best_estimator_, dict(xgb_search.best_params_), time.perf_counter() - t0)
    )

    return results


def run_training_pipeline(
    train_path: Path = TRAIN_PARQUET_PATH,
    val_path: Path = VAL_PARQUET_PATH,
    test_path: Path = TEST_PARQUET_PATH,
    tracking_uri: str = MLFLOW_TRACKING_URI,
    experiment_name: str = MLFLOW_EXPERIMENT_NAME,
    registered_model_name: str = MLFLOW_REGISTERED_MODEL_NAME,
    model_output_path: Path = MODEL_PATH,
    metadata_output_path: Path = MODEL_METADATA_PATH,
    comparison_output_path: Path = MODEL_COMPARISON_PATH,
    assets_dir: Path = ASSETS_DIR,
    register_model: bool = True,
) -> dict[str, Any]:
    """Train all 5 models, log to MLflow, select & evaluate champion, and export runtime bundle."""
    ensure_directories()
    assets_dir.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    train_df = pd.read_parquet(train_path)
    val_df = pd.read_parquet(val_path)
    test_df = pd.read_parquet(test_path)

    X_train = train_df[FEATURE_COLUMNS].astype(float)
    y_train = train_df["is_phishing"].astype(int).to_numpy()
    groups_train = train_df["domain_group"].astype(str).to_numpy()

    X_val = val_df[FEATURE_COLUMNS].astype(float)
    y_val = val_df["is_phishing"].astype(int).to_numpy()

    X_test = test_df[FEATURE_COLUMNS].astype(float)
    y_test = test_df["is_phishing"].astype(int).to_numpy()

    dataset_version = _load_dataset_version_tag()

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)

    trained_models = _build_candidate_trainers(X_train, y_train, groups_train)

    comparison_records: list[dict[str, Any]] = []
    roc_entries: list[tuple[str, np.ndarray, np.ndarray, float]] = []
    signature = infer_signature(X_train.head(10), np.zeros(10, dtype=int))

    best_record: dict[str, Any] | None = None
    best_estimator: Any = None
    best_importances: list[tuple[str, float]] = []

    for model_name, estimator, params, train_time_sec in trained_models:
        val_metrics, val_pred, val_prob = evaluate_binary_classifier(estimator, X_val, y_val)
        importances = extract_feature_importance(estimator, FEATURE_COLUMNS)

        cm_path = assets_dir / f"cm_{model_name.lower()}_val.png"
        roc_path = assets_dir / f"roc_{model_name.lower()}_val.png"
        fi_path = assets_dir / f"fi_{model_name.lower()}.png"

        save_confusion_matrix_plot(
            y_val, val_pred, f"{model_name} – Validation Confusion Matrix", cm_path
        )
        save_roc_curve_plot(
            [(model_name, y_val, val_prob, float(val_metrics["roc_auc"]))],
            roc_path,
            title=f"{model_name} – Validation ROC Curve",
        )
        save_feature_importance_plot(importances, model_name, fi_path)
        roc_entries.append((model_name, y_val, val_prob, float(val_metrics["roc_auc"])))

        with mlflow.start_run(run_name=model_name) as run:
            mlflow.set_tag("dataset_version", dataset_version)
            mlflow.set_tag("model_family", model_name)
            mlflow.log_params({**params, "num_features": len(FEATURE_COLUMNS), "train_rows": len(X_train)})
            mlflow.log_metrics(
                {
                    "val_accuracy": float(val_metrics["accuracy"]),
                    "val_precision": float(val_metrics["precision"]),
                    "val_recall": float(val_metrics["recall"]),
                    "val_f1_score": float(val_metrics["f1_score"]),
                    "val_roc_auc": float(val_metrics["roc_auc"]),
                    "val_brier_score": float(val_metrics["brier_score"]),
                    "val_fpr": float(val_metrics["false_positive_rate"]),
                    "val_fnr": float(val_metrics["false_negative_rate"]),
                    "training_time_sec": round(train_time_sec, 4),
                    "val_inference_ms_per_1k": float(val_metrics["inference_ms_per_1k"]),
                }
            )
            mlflow.log_artifact(str(cm_path), artifact_path="plots")
            mlflow.log_artifact(str(roc_path), artifact_path="plots")
            mlflow.log_artifact(str(fi_path), artifact_path="plots")
            mlflow.sklearn.log_model(
                sk_model=estimator,
                name="model",
                signature=signature,
                input_example=X_train.head(3),
                serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_CLOUDPICKLE,
            )
            run_id = run.info.run_id

        record = {
            "model_name": model_name,
            "mlflow_run_id": run_id,
            "params": params,
            "training_time_sec": round(train_time_sec, 4),
            "validation_metrics": val_metrics,
            "top_features": importances[:10],
        }
        comparison_records.append(record)

        # Select champion strictly on validation performance (F1 -> Recall -> ROC-AUC)
        score_tuple = (
            float(val_metrics["f1_score"]),
            float(val_metrics["recall"]),
            float(val_metrics["roc_auc"]),
        )
        if best_record is None or score_tuple > (
            float(best_record["validation_metrics"]["f1_score"]),
            float(best_record["validation_metrics"]["recall"]),
            float(best_record["validation_metrics"]["roc_auc"]),
        ):
            best_record = record
            best_estimator = estimator
            best_importances = importances

    assert best_record is not None and best_estimator is not None

    # Save combined validation ROC comparison chart
    combined_roc_path = assets_dir / "roc_comparison_val.png"
    save_roc_curve_plot(roc_entries, combined_roc_path, title="Validation ROC Curves – All Models")

    # Evaluate selected champion ONCE on untouched test set
    test_metrics, test_pred, test_prob = evaluate_binary_classifier(best_estimator, X_test, y_test)
    champion_cm_test_path = assets_dir / "champion_confusion_matrix_test.png"
    champion_roc_test_path = assets_dir / "champion_roc_test.png"
    champion_cal_test_path = assets_dir / "champion_calibration_test.png"
    champion_fi_path = assets_dir / "champion_feature_importance.png"

    save_confusion_matrix_plot(
        y_test,
        test_pred,
        f"Champion ({best_record['model_name']}) – Untouched Test Confusion Matrix",
        champion_cm_test_path,
    )
    save_roc_curve_plot(
        [(best_record["model_name"], y_test, test_prob, float(test_metrics["roc_auc"]))],
        champion_roc_test_path,
        title=f"Champion ({best_record['model_name']}) – Untouched Test ROC Curve",
    )
    save_calibration_plot(
        y_test,
        test_prob,
        best_record["model_name"],
        float(test_metrics["brier_score"]),
        champion_cal_test_path,
    )
    save_feature_importance_plot(best_importances, best_record["model_name"], champion_fi_path)

    # Log test metrics & register champion in MLflow Model Registry
    registered_version = "unregistered"
    with mlflow.start_run(run_id=best_record["mlflow_run_id"]):
        mlflow.set_tag("selection_status", "champion")
        mlflow.log_metrics(
            {
                "test_accuracy": float(test_metrics["accuracy"]),
                "test_precision": float(test_metrics["precision"]),
                "test_recall": float(test_metrics["recall"]),
                "test_f1_score": float(test_metrics["f1_score"]),
                "test_roc_auc": float(test_metrics["roc_auc"]),
                "test_brier_score": float(test_metrics["brier_score"]),
                "test_fpr": float(test_metrics["false_positive_rate"]),
                "test_fnr": float(test_metrics["false_negative_rate"]),
            }
        )
        mlflow.log_artifact(str(combined_roc_path), artifact_path="champion_plots")
        mlflow.log_artifact(str(champion_cm_test_path), artifact_path="champion_plots")
        mlflow.log_artifact(str(champion_roc_test_path), artifact_path="champion_plots")
        mlflow.log_artifact(str(champion_cal_test_path), artifact_path="champion_plots")

    if register_model:
        model_uri = f"runs:/{best_record['mlflow_run_id']}/model"
        mv = mlflow.register_model(model_uri=model_uri, name=registered_model_name)
        client = MlflowClient(tracking_uri=tracking_uri)
        client.set_registered_model_alias(
            name=registered_model_name,
            alias="champion",
            version=str(mv.version),
        )
        registered_version = str(mv.version)

    # Export standalone inference bundle (no MLflow server required at runtime)
    model_output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_estimator, model_output_path)

    metadata = {
        "trained_at": datetime.now(UTC).isoformat(),
        "champion_model": best_record["model_name"],
        "registered_model_name": registered_model_name,
        "registered_model_version": registered_version,
        "champion_alias": "champion",
        "mlflow_run_id": best_record["mlflow_run_id"],
        "dataset_version_sha256_prefix": dataset_version,
        "feature_columns": FEATURE_COLUMNS,
        "train_rows": len(X_train),
        "val_rows": len(X_val),
        "test_rows": len(X_test),
        "champion_params": best_record["params"],
        "champion_validation_metrics": best_record["validation_metrics"],
        "champion_test_metrics": test_metrics,
        "global_feature_importance": best_importances,
        "calibration_note": (
            "Model outputs predicted probability P(is_phishing=1) evaluated with Brier score "
            "on the untouched test split. Heuristic risk tier (Low/Medium/High) combines this "
            "probability with explicit static rule flags and is reported separately."
        ),
    }

    metadata_output_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    comparison_payload = {
        "generated_at": metadata["trained_at"],
        "dataset_version_sha256_prefix": dataset_version,
        "champion_model": best_record["model_name"],
        "registered_model_version": registered_version,
        "models": comparison_records,
        "champion_test_metrics": test_metrics,
    }
    comparison_output_path.write_text(
        json.dumps(comparison_payload, indent=2), encoding="utf-8"
    )
    return metadata
