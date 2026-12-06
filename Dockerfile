FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    DATABASE_PATH=/app/data/workplace_counterattack.db \
    COOKIE_SECURE=auto

# Install openssl for Alipay RSA2 signing & verification
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY ai_module /app/ai_module
COPY backend /app/backend
COPY frontend /app/frontend
COPY game_engine /app/game_engine
COPY image_module /app/image_module
COPY payment_module /app/payment_module
COPY .env.example /app/.env.example

RUN mkdir -p /app/data/generated_portraits \
    && useradd -m -u 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8080
VOLUME ["/app/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/api/health', timeout=3)"

CMD ["python3", "backend/server.py"]
