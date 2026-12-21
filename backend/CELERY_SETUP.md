# Celery Job Queue Setup

This document explains the Celery and Redis setup for background job processing in the AI Lead Generation SaaS platform.

## Overview

The system uses **Celery** with **Redis** as the message broker to handle background tasks:
- Business enrichment (web scraping, LLM extraction)
- Lead generation (multi-source scraping, validation, scoring)

## Architecture

```
FastAPI API
    ↓
Enqueue Task → Redis (Message Broker)
    ↓
Celery Workers (4 concurrent) → Process Tasks
    ↓
Store Results → Redis (Result Backend) + Supabase DB
```

## Configuration

### Requirements (from requirements.md)

- **19.1**: Enqueue Celery tasks to Job_Queue when enrichment/lead generation triggered
- **19.2**: Use Redis as message broker
- **19.3**: Run Celery workers with concurrency of 4
- **19.4**: Task time limit of 3600 seconds (1 hour) maximum
- **19.5**: Task soft time limit of 3000 seconds (50 minutes)
- **19.10**: Retry failed tasks up to 2 times with exponential backoff

### Celery Configuration (`app/celery_app.py`)

```python
worker_concurrency = 4           # 4 concurrent workers
task_time_limit = 3600          # 1 hour hard limit
task_soft_time_limit = 3000     # 50 minutes soft limit
task_max_retries = 2            # Retry up to 2 times
```

### Task Routing

- **enrichment queue**: Business enrichment tasks
- **scraping queue**: Lead generation tasks
- **default queue**: General tasks

## Setup Instructions

### 1. Install Dependencies

Dependencies are already defined in `pyproject.toml`:
```bash
cd backend
poetry install
```

### 2. Start Redis

Using Docker Compose:
```bash
# From project root
docker-compose up -d redis
```

Verify Redis is running:
```bash
docker-compose ps redis
docker logs freedom-redis
```

### 3. Configure Environment Variables

Update `backend/.env`:
```env
# Redis
REDIS_URL=redis://localhost:6379/0

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

### 4. Start Celery Worker

#### Development (single worker)
```bash
cd backend
poetry run celery -A app.celery_app worker --loglevel=info --concurrency=4
```

#### Production (with autoscaling)
```bash
cd backend
poetry run celery -A app.celery_app worker \
  --loglevel=info \
  --concurrency=4 \
  --max-tasks-per-child=1000 \
  --time-limit=3600 \
  --soft-time-limit=3000
```

#### Multiple Queues (recommended)
```bash
# Enrichment worker
celery -A app.celery_app worker -Q enrichment --concurrency=2 -n enrichment@%h

# Scraping worker
celery -A app.celery_app worker -Q scraping --concurrency=2 -n scraping@%h
```

### 5. Test the Setup

Run the test script:
```bash
cd backend
poetry run python test_celery_setup.py
```

Expected output:
```
✓ Redis connection successful!
✓ Task completed successfully!
✓ All tests passed! Celery setup is working correctly.
```

## Usage

### Enqueuing Tasks

```python
from app.tasks.test_tasks import test_basic_task

# Enqueue task
result = test_basic_task.apply_async(
    args=["Hello from API"],
    queue="default"
)

# Get task ID
task_id = result.id

# Check task state
state = result.state  # PENDING, PROGRESS, SUCCESS, FAILURE

# Get result (blocking)
task_result = result.get(timeout=10)
```

### Task with Progress Updates

```python
from app.celery_app import celery_app

@celery_app.task(bind=True, name="my_long_task")
def my_long_task(self, total_steps: int):
    for i in range(total_steps):
        # Update progress
        self.update_state(
            state="PROGRESS",
            meta={
                "current": i + 1,
                "total": total_steps,
                "status": f"Processing step {i + 1}"
            }
        )
        # Do work...
    
    return {"status": "completed"}
```

### Task with Retry Logic

```python
from app.celery_app import celery_app

@celery_app.task(
    bind=True,
    name="my_retry_task",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 2, "countdown": 60}
)
def my_retry_task(self, arg):
    # Task will retry up to 2 times on any exception
    # with 60 second delay between retries
    pass
```

## Monitoring

### Celery Flower (Web UI)

Install Flower:
```bash
poetry add flower
```

Start Flower:
```bash
celery -A app.celery_app flower --port=5555
```

Access dashboard: http://localhost:5555

### CLI Monitoring

```bash
# View active tasks
celery -A app.celery_app inspect active

# View registered tasks
celery -A app.celery_app inspect registered

# View worker stats
celery -A app.celery_app inspect stats

# Purge all tasks
celery -A app.celery_app purge
```

## Task Files

### Current Tasks

1. **test_tasks.py**: Testing tasks
   - `test_basic_task`: Basic task execution test
   - `test_long_running_task`: Progress update test
   - `test_retry_task`: Retry logic test

### To Be Implemented

1. **enrichment_tasks.py**: Business enrichment
   - `enrich_business(business_id)`: Scrape and extract business data
   - `scrape_website(url)`: Website scraping
   - `extract_with_llm(content)`: LLM data extraction

2. **scraping_tasks.py**: Lead generation
   - `generate_leads(job_id, strategy)`: Main lead generation task
   - `scrape_google_maps(query)`: Google Maps scraping
   - `scrape_justdial(query)`: JustDial scraping
   - `scrape_indiamart(query)`: IndiaMART scraping
   - `scrape_linkedin(query)`: LinkedIn scraping

## Troubleshooting

### Redis Connection Failed

```
Error: Error 10061 connecting to localhost:6379
```

**Solution**: Start Redis
```bash
docker-compose up -d redis
```

### Celery Worker Not Running

```
Error: Task execution timed out
```

**Solution**: Start Celery worker
```bash
celery -A app.celery_app worker --loglevel=info --concurrency=4
```

### Task Stuck in PENDING

**Causes**:
1. Worker not running or crashed
2. Task name mismatch
3. Redis connection lost

**Solution**:
1. Restart worker
2. Check task name matches registration
3. Verify Redis is accessible

### Worker Out of Memory

**Solution**: Set max tasks per child
```bash
celery -A app.celery_app worker --max-tasks-per-child=1000
```

## Production Deployment

### Systemd Service (Linux)

Create `/etc/systemd/system/celery-worker.service`:
```ini
[Unit]
Description=Celery Worker
After=network.target redis.service

[Service]
Type=forking
User=www-data
Group=www-data
WorkingDirectory=/var/www/backend
Environment="PATH=/var/www/backend/.venv/bin"
ExecStart=/var/www/backend/.venv/bin/celery -A app.celery_app worker \
  --loglevel=info \
  --concurrency=4 \
  --max-tasks-per-child=1000 \
  --time-limit=3600 \
  --soft-time-limit=3000 \
  --pidfile=/var/run/celery/%n.pid \
  --logfile=/var/log/celery/%n.log

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable celery-worker
sudo systemctl start celery-worker
sudo systemctl status celery-worker
```

### Docker Deployment

Create `Dockerfile.celery`:
```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml poetry.lock ./
RUN pip install poetry && poetry install --no-dev

COPY app/ ./app/
CMD ["celery", "-A", "app.celery_app", "worker", "--loglevel=info", "--concurrency=4"]
```

Add to `docker-compose.yml`:
```yaml
celery-worker:
  build:
    context: ./backend
    dockerfile: Dockerfile.celery
  depends_on:
    - redis
  environment:
    - REDIS_URL=redis://redis:6379/0
    - CELERY_BROKER_URL=redis://redis:6379/0
    - CELERY_RESULT_BACKEND=redis://redis:6379/0
  restart: unless-stopped
```

## References

- [Celery Documentation](https://docs.celeryproject.org/)
- [Redis Documentation](https://redis.io/documentation)
- [FastAPI + Celery Guide](https://fastapi.tiangolo.com/tutorial/background-tasks/)

