# MLflow Experiment Tracking & Model Registry Guide

PhishGuard AI uses a **local SQLite-backed MLflow tracking store** (`sqlite:///mlruns.db`) for experiment comparison, artifact logging, model signatures, and Model Registry governance.

> **Important:** The deployed Gradio app (`app.py`) and Docker container do **not** require a running MLflow server during inference. Once the champion model is selected and registered in MLflow, `src/train.py` exports the identical fitted pipeline to `models/champion_pipeline.joblib` and `models/model_metadata.json`.

---

## 1. Exact Commands

### Run Training & MLflow Logging
From `PhishGuard-AI/`:
```powershell
# Windows PowerShell
.\.venv\Scripts\python.exe scripts/run_train.py
```
```bash
# macOS / Linux
.venv/bin/python scripts/run_train.py
```

### Run via MLflow Project (`MLproject`)
```powershell
.\.venv\Scripts\mlflow.exe run . -e train --env-manager=local
```

### Start the MLflow Tracking & Registry UI
```powershell
# Windows PowerShell
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlruns.db --host 127.0.0.1 --port 5000
```
```bash
# macOS / Linux
.venv/bin/mlflow ui --backend-store-uri sqlite:///mlruns.db --host 127.0.0.1 --port 5000
```
Then open `http://127.0.0.1:5000` in your browser.

---

## 2. What Is Logged per Candidate Model Run
1. **Tags:** `dataset_version` (SHA-256 prefix of UCI PhiUSIIL CSV), `model_family`, and `selection_status=champion` on the winning run.
2. **Parameters:** Model hyperparameters (`n_estimators`, `max_depth`, `learning_rate`, `C`, etc.), `num_features=27`, `train_rows`.
3. **Validation Metrics:** `val_accuracy`, `val_precision`, `val_recall`, `val_f1_score`, `val_roc_auc`, `val_brier_score`, `val_fpr`, `val_fnr`, `training_time_sec`, `val_inference_ms_per_1k`.
4. **Champion Untouched Test Metrics:** `test_accuracy`, `test_precision`, `test_recall`, `test_f1_score`, `test_roc_auc`, `test_brier_score`, `test_fpr`, `test_fnr`.
5. **Visual Artifacts (`plots/` & `champion_plots/`):** Confusion matrices, ROC curves, calibration reliability curve, and global feature importance bar charts.
6. **Model Packaging & Signature:** `mlflow.sklearn.log_model` with `infer_signature` and `input_example`.
7. **Model Registry:** Winning model registered under `PhishGuardChampion` with alias **`@champion`**.
