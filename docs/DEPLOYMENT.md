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

## 3. Hugging Face Spaces Deployment (Free CPU Tier)
`README.md` includes the Hugging Face Spaces YAML frontmatter (`sdk: docker`, `app_port: 7860`).

### Manual Deployment Steps (Only After User Approval)
1. Create a new Space on `https://huggingface.co/spaces` with **SDK: Docker** and **Hardware: CPU basic (free)**.
2. Copy the minimal runtime files (`app.py`, `requirements.txt`, `Dockerfile`, `README.md`, `src/`, `models/`, `assets/`) — or push via Git/Jenkins Stage 11 (after Stage 10 Dependency Security Audit Gate).
3. Ensure **no** `.env`, `mlruns.db`, `data/raw/`, or `data/processed/*.parquet` files are uploaded.
4. Once built, verify all 6 tabs and note that local SQLite analytics reset if the free Space restarts.
