# Quick Start: Celery & Redis

## Prerequisites
✅ Docker Desktop running  
✅ Python 3.11+ installed  
✅ Dependencies installed

## Install Dependencies

```bash
cd backend
pip install celery redis
```

## Start Services

### 1. Start Redis (Terminal 1)
```bash
# From project root
docker compose up -d redis

# Verify
docker compose ps
docker logs freedom-redis
```

### 2. Start Celery Worker (Terminal 2)
```bash
cd backend
celery -A app.celery_app worker --loglevel=info --concurrency=4
```

## Validate Setup

### Without Services (Config Only)
```bash
cd backend
python validate_celery_config.py
```

### With Services (Full Test)
```bash
cd backend
python test_celery_setup.py
```

## Expected Output

### Celery Worker Started Successfully:
```
[2024-12-13 ...]
[config]
.> app:         freedom_tasks
.> transport:   redis://localhost:6379/0
.> results:     redis://localhost:6379/0
.> concurrency: 4 (prefork)

[tasks]
  . test_basic_task
  . test_long_running_task
  . test_retry_task

[2024-12-13 ...] Connected to redis://localhost:6379/0
[2024-12-13 ...] ready.
```

### Test Suite Passed:
```
✓ All tests passed! Celery setup is working correctly.
```

## Stop Services

```bash
# Stop Redis
docker compose down

# Stop Celery worker
Ctrl + C in Terminal 2
```

## Troubleshooting

### Redis Connection Failed
- Ensure Docker Desktop is running
- Run: `docker compose up -d redis`

### Celery Worker Not Starting
- Check if Celery is installed: `celery --version`
- Verify config imports: `python validate_celery_config.py`

### Task Not Executing
- Ensure worker is running
- Check worker logs for errors
- Verify Redis is accessible

## Next Steps

After successful validation:
1. Implement enrichment tasks (`app/tasks/enrichment_tasks.py`)
2. Implement scraping tasks (`app/tasks/scraping_tasks.py`)
3. Integrate with FastAPI endpoints
4. Add database job tracking

## Reference

- Full documentation: `backend/CELERY_SETUP.md`
- Implementation summary: `backend/TASK_1.3_IMPLEMENTATION_SUMMARY.md`

