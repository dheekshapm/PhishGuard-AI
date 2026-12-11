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

## 3. Hugging Face Spaces Deployment (Gradio SDK / ZeroGPU Free)
`README.md` includes the Hugging Face Spaces YAML frontmatter configured for Gradio Spaces (`sdk: gradio`, `sdk_version: 6.33.0`, `python_version: "3.12"`, `app_file: app.py`, `license: mit`).

### ZeroGPU & CPU Compatibility Notes
- **Pure CPU ML Inference:** PhishGuard AI's exported `DecisionTreeClassifier` (`models/champion_pipeline.joblib`) and `shap.TreeExplainer` run entirely on CPU in sub-millisecond time without requiring `torch` or CUDA dependencies in `requirements.txt`.
- **ZeroGPU Startup Probe:** `app.py` includes a guarded optional `import spaces` startup probe (`_zerogpu_startup_probe` wrapped with `spaces.GPU(duration=5)` only when `spaces` is pre-installed by Hugging Face's ZeroGPU runtime). No GPU quota is consumed during URL scans, and local/Docker execution remains zero-GPU-dependency.
- **Host/Port Binding:** `app.py` honors `APP_HOST` / `GRADIO_SERVER_NAME` and `APP_PORT` / `GRADIO_SERVER_PORT` (defaulting to port `7860`) so it binds cleanly inside Hugging Face Gradio Spaces, Docker, and local environments.

### Manual / CI Deployment Steps (Only After User Approval)
1. Configure Space `dheekshapm/PhishGuard-AI` on `https://huggingface.co/spaces` with **SDK: Gradio** and **Hardware: ZeroGPU (Free)** (or **CPU basic (free)**).
2. Stage and upload only the minimal runtime bundle (`app.py`, `requirements.txt`, `README.md`, `LICENSE`, `src/`, `models/`, `assets/`, `data/processed/*.json`) — automated via Jenkins Stage 9 & Stage 11 (after passing Stage 10 `Dependency Security Audit Gate`).
3. Ensure **no** `Dockerfile`, `.env`, `.venv/`, `data/*.db`, `mlruns.db`, `data/raw/`, `data/processed/*.parquet`, or `__pycache__/` files are included in the Space upload.
4. Once built, verify all 6 tabs and note that local SQLite analytics (`data/phishguard.db`, initialized automatically at startup) reset if the free Space restarts.
