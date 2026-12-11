# Deployment Guide – Local, Docker & Hugging Face Spaces

## 1. Local Development Execution
```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Start Gradio dashboard (loads models/champion_pipeline.joblib directly)
python app.py
```
Open `http://127.0.0.1:7860` (or `http://localhost:7860`).

---

## 2. Docker Deployment (CPU-Only, Non-Root)
Build and run locally:
```powershell
docker build -t phishguard-ai:latest .
docker run -d --name phishguard-app -p 7860:7860 -e STORE_RAW_URLS=false phishguard-ai:latest
```
Verify container health and logs:
```powershell
docker ps
docker logs phishguard-app
```
Stop and remove container:
```powershell
docker stop phishguard-app && docker rm phishguard-app
```

---

## 3. Hugging Face Spaces Deployment (Gradio SDK, CPU-Only / ZeroGPU Notes)
`README.md` includes the Hugging Face Spaces YAML frontmatter configured for Gradio Spaces (`sdk: gradio`, `sdk_version: 6.33.0`, `python_version: "3.12"`, `app_file: app.py`, `license: mit`).

### Hardware & ZeroGPU Compatibility Notes
- **Pure CPU ML Inference:** PhishGuard AI's exported `DecisionTreeClassifier` (`models/champion_pipeline.joblib`) and `shap.TreeExplainer` run entirely on CPU in sub-millisecond time without requiring `torch`, `spaces`, or CUDA dependencies in `requirements.txt`.
- **Recommended Free Hardware (`CPU basic` vs `ZeroGPU`):** Because PhishGuard AI is CPU-only, the unnecessary ZeroGPU startup probe was removed from `app.py`. Use **CPU basic (free)** in Hugging Face Space Settings (if **ZeroGPU** hardware is selected without a `@spaces.GPU`-decorated function, Hugging Face's ZeroGPU runtime raises `RuntimeError: No @spaces.GPU function detected during startup`).
- **Host/Port Binding:** `app.py` honors `APP_HOST` / `GRADIO_SERVER_NAME` and `APP_PORT` / `GRADIO_SERVER_PORT` (defaulting to port `7860`) so it binds cleanly inside Hugging Face Gradio Spaces, Docker, and local environments.

### Jenkins CI vs. CD Execution Modes (`DEPLOY_TO_HF`)
- **CI-Only Mode (`DEPLOY_TO_HF=false`, default):** Executes Stages 1–9 (tests, model validation, Docker build, `dist_hf/` staging), runs `pip check` and `pip-audit` in Stage 10, archives JUnit XML + `pip-audit-*.txt` + build metadata, marks the build **`UNSTABLE`** if vulnerabilities remain (never reporting the audit as passed), and skips Stage 11.
- **CD Mode (`DEPLOY_TO_HF=true`):** Enforces Stage 10 as a **hard blocking gate**; Stage 11 deploys `dist_hf/` to `HF_SPACE_ID` only on `main` after Stage 10 passes with zero vulnerabilities and manual `input` approval is granted.

### Manual / CI Deployment Steps (Only After User Approval)
1. Configure Space `dheekshapm/PhishGuard-AI` on `https://huggingface.co/spaces` with **SDK: Gradio** and **Hardware: CPU basic (free)**.
2. Trigger Jenkins with `DEPLOY_TO_HF=true` on `main` (or stage `app.py`, `requirements.txt`, `README.md`, `LICENSE`, `src/`, `models/`, `assets/`, `data/processed/*.json` after Stage 10 passes).
3. Ensure **no** `Dockerfile`, `.env`, `.venv/`, `data/*.db`, `mlruns.db`, `data/raw/`, `data/processed/*.parquet`, or `__pycache__/` files are included in the Space upload.
4. Once built, verify all 6 tabs and note that local SQLite analytics (`data/phishguard.db`, initialized automatically at startup) reset if the free Space restarts.
