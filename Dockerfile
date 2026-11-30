# Multi-stage Dockerfile for VaaniNIPUN
# Starts out of the box with zero .env file or keys required (MOD-05 & AC-13)
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/packages/engine:/app \
    APP_MODE=demo \
    DATABASE_URL=sqlite:////data/app.db \
    AUDIO_RETENTION_DAYS=0 \
    ASR_PROVIDER=webspeech

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-noto-core \
    fonts-noto-ui-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY apps/api/requirements.txt /app/apps/api/requirements.txt
RUN pip install --no-cache-dir -r /app/apps/api/requirements.txt weasyprint>=61.0

COPY packages/engine /app/packages/engine
COPY packages/contracts/schemas /app/packages/contracts/schemas
COPY docs/nipun_reference /app/docs/nipun_reference
COPY packs /app/packs
COPY configs /app/configs
COPY apps/api /app/apps/api
COPY apps/speech-worker /app/apps/speech-worker

RUN mkdir -p /data && useradd -m -u 10001 vaani && chown -R vaani:vaani /app /data
USER vaani

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=3 CMD curl -fsS http://localhost:8000/readyz || exit 1

CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
