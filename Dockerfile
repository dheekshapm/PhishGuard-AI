# CPU-optimized container for PhishGuard AI (Gradio + Hugging Face Spaces)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    APP_HOST=0.0.0.0 \
    APP_PORT=7860 \
    STORE_RAW_URLS=false

WORKDIR /app

# Install minimal system dependencies for healthcheck & scientific wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (compatible with Hugging Face Spaces UID 1000)
RUN useradd -m -u 1000 appuser

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy only runtime application code, exported champion model, static plots, and JSON summaries
COPY app.py .
COPY src/ ./src/
COPY models/ ./models/
COPY assets/ ./assets/
COPY data/processed/*.json ./data/processed/

# Ensure runtime SQLite directory exists and is writable by non-root user
RUN mkdir -p /app/data && chown -R appuser:appuser /app

USER appuser
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
    CMD curl -f http://localhost:7860/ || exit 1

CMD ["python", "app.py"]
