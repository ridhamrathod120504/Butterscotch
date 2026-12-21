#!/usr/bin/env bash
set -euo pipefail

# If external REDIS_URL (e.g. Upstash) is not provided, start local Redis inside the Space
if [ -z "${REDIS_URL:-}" ]; then
  echo "REDIS_URL not set; starting local redis-server..."
  redis-server --daemonize yes --dir /tmp
  export REDIS_URL="redis://127.0.0.1:6379/0"
  export CELERY_BROKER_URL="${CELERY_BROKER_URL:-redis://127.0.0.1:6379/0}"
  export CELERY_RESULT_BACKEND="${CELERY_RESULT_BACKEND:-redis://127.0.0.1:6379/1}"
fi

# Start Celery worker & beat in background
celery -A app.celery_app worker --loglevel=info --concurrency=2 -Q default,enrichment,scraping &
celery -A app.celery_app beat --loglevel=info &

# Start FastAPI + Socket.io on Hugging Face Spaces port 7860
exec uvicorn app.main:socket_app --host 0.0.0.0 --port "${PORT:-7860}"
