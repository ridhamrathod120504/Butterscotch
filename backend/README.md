# Backend - AI Lead Generation SaaS

FastAPI application with Python 3.12, Celery, Redis, and Supabase.

## Tech Stack

- **FastAPI**: Modern Python API framework
- **Python 3.12**: Latest Python features
- **Poetry**: Dependency management (optional)
- **Celery**: Background task processing
- **Redis**: Message broker and caching
- **Supabase**: PostgreSQL database with auth
- **OpenAI**: AI-powered data extraction
- **Playwright**: Web scraping automation
- **BeautifulSoup4**: HTML parsing

## Getting Started

### Option 1: Using pip

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Option 2: Using Poetry

```bash
# Install Poetry first
# https://python-poetry.org/docs/#installation

# Install dependencies
poetry install

# Activate virtual environment
poetry shell
```

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
# Edit .env with your credentials
```

### Run Development Server

```bash
uvicorn app.main:app --reload
```

API will be available at:
- **API**: http://localhost:8000
- **Docs**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc

### Run Celery Worker

In a separate terminal:

```bash
celery -A app.tasks.celery worker --loglevel=info
```

### Install Playwright Browsers

```bash
playwright install
```

## Project Structure

```
backend/
├── app/
│   ├── api/              # API endpoints
│   │   └── v1/          # API version 1
│   ├── models/          # Database models
│   ├── schemas/         # Pydantic schemas
│   ├── services/        # Business logic
│   ├── scrapers/        # Web scraping modules
│   ├── tasks/           # Celery background tasks
│   ├── db/              # Database clients
│   ├── utils/           # Utilities
│   ├── config.py        # Configuration
│   ├── dependencies.py  # FastAPI dependencies
│   └── main.py          # FastAPI app
│
├── tests/               # Tests
├── pyproject.toml       # Poetry config
├── requirements.txt     # pip requirements
└── README.md
```

## Development

### Run Tests

```bash
pytest
```

### Code Formatting

```bash
black app/
```

### Code Linting

```bash
ruff check app/
```

## API Documentation

Once the server is running, visit:
- Interactive docs: http://localhost:8000/api/docs
- Alternative docs: http://localhost:8000/api/redoc

## Adding New Endpoints

1. Create endpoint file in `app/api/v1/`
2. Import and include router in `app/main.py`
3. Add schemas in `app/schemas/`
4. Add business logic in `app/services/`

Example:

```python
# app/api/v1/example.py
from fastapi import APIRouter

router = APIRouter()

@router.get("/")
async def get_examples():
    return {"message": "Hello"}
```

```python
# app/main.py
from app.api.v1 import example

app.include_router(example.router, prefix="/api/v1/examples", tags=["examples"])
```

## Learn More

- [FastAPI Documentation](https://fastapi.tiangolo.com)
- [Celery Documentation](https://docs.celeryproject.org)
- [Playwright Python](https://playwright.dev/python)
- [Supabase Python](https://supabase.com/docs/reference/python)
