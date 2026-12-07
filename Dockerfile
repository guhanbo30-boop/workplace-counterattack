FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    DATABASE_PATH=/app/data/workplace_counterattack.db \
    COOKIE_SECURE=auto \
    ALLOW_IFRAME=1

# Install openssl for Alipay RSA2 signing & verification
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com -r /app/requirements.txt \
    || pip install --no-cache-dir -r /app/requirements.txt

COPY ai_module /app/ai_module
COPY backend /app/backend
COPY frontend /app/frontend
COPY game_engine /app/game_engine
COPY image_module /app/image_module
COPY payment_module /app/payment_module

RUN useradd -m -u 10001 appuser \
    && command -v runuser

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/api/health', timeout=3)"

# Railway mounts the volume after the image is built. Initialize it before dropping privileges.
CMD ["sh", "-ec", "install -d -o appuser -g appuser -m 0750 /app/data /app/data/generated_portraits; exec runuser -u appuser -- python3 backend/server.py"]
