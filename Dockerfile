FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /opt/keli

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /opt/keli/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /opt/keli/backend/requirements.txt

COPY backend /opt/keli/backend
COPY frontend /opt/keli/frontend

WORKDIR /opt/keli/backend
RUN mkdir -p uploads && chmod +x scripts/entrypoint.sh

EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=5 CMD curl -fsS http://localhost:8000/api/v1/system/liveness || exit 1

ENTRYPOINT ["./scripts/entrypoint.sh"]
