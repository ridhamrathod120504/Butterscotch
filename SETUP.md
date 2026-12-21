# AI Lead Generation SaaS - Setup Guide

## Project Structure

```
freedom/
├── frontend/           # Next.js 15 + React 19 + TypeScript + Tailwind CSS
│   ├── app/           # Next.js app directory
│   ├── components/    # React components (shadcn/ui)
│   ├── lib/           # Utility functions
│   └── package.json
│
├── backend/           # FastAPI + Python 3.12 + Poetry
│   ├── app/
│   │   ├── api/       # API routes
│   │   ├── models/    # Database models
│   │   ├── schemas/   # Pydantic schemas
│   │   ├── services/  # Business logic
│   │   ├── scrapers/  # Web scraping modules
│   │   ├── tasks/     # Celery background tasks
│   │   ├── db/        # Database clients
│   │   └── utils/     # Utility functions
│   ├── pyproject.toml
│   └── requirements.txt
│
└── README.md
```

## Prerequisites

- **Node.js**: 18.x or higher (LTS recommended)
- **Python**: 3.12 or higher
- **Poetry**: Python dependency management (optional but recommended)
- **Redis**: For Celery task queue
- **Supabase**: PostgreSQL database with authentication

## Frontend Setup

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Configure Environment

Create a `.env.local` file:

```bash
# API
NEXT_PUBLIC_API_URL=http://localhost:8000

# Supabase
NEXT_PUBLIC_SUPABASE_URL=your_supabase_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
```

### 3. Run Development Server

```bash
npm run dev
```

The frontend will be available at: **http://localhost:3000**

### 4. Build for Production

```bash
npm run build
npm start
```

## Backend Setup

### Option 1: Using Poetry (Recommended)

#### 1. Install Poetry

```bash
# Windows
(Invoke-WebRequest -Uri https://install.python-poetry.org -UseBasicParsing).Content | python -

# macOS/Linux
curl -sSL https://install.python-poetry.org | python3 -
```

#### 2. Install Dependencies

```bash
cd backend
poetry install
```

#### 3. Activate Virtual Environment

```bash
poetry shell
```

### Option 2: Using pip

#### 1. Create Virtual Environment

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

#### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment

Create a `.env` file in the `backend/` directory:

```bash
# Application
APP_NAME=AI Lead Generation SaaS
DEBUG=True

# CORS
CORS_ORIGINS=["http://localhost:3000","http://localhost:3001"]

# Database (Supabase)
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key

# Redis
REDIS_URL=redis://localhost:6379/0

# OpenAI
OPENAI_API_KEY=your_openai_api_key

# JWT
JWT_SECRET_KEY=your-secret-key-change-in-production
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=30

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

### Run Development Server

```bash
# Using Poetry
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Using pip
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The backend API will be available at: **http://localhost:8000**

API documentation: **http://localhost:8000/api/docs**

## Redis Setup

### Windows

1. Download Redis from: https://github.com/microsoftarchive/redis/releases
2. Extract and run `redis-server.exe`

### macOS

```bash
brew install redis
brew services start redis
```

### Linux

```bash
sudo apt-get install redis-server
sudo systemctl start redis
```

## Celery Worker Setup

In a separate terminal, start the Celery worker:

```bash
cd backend

# Using Poetry
poetry run celery -A app.tasks.celery worker --loglevel=info

# Using pip
celery -A app.tasks.celery worker --loglevel=info
```

## Playwright Setup (for web scraping)

Install Playwright browsers:

```bash
# Using Poetry
poetry run playwright install

# Using pip
playwright install
```

## Database Setup (Supabase)

1. Create a Supabase project at https://supabase.com
2. Get your project URL and anon key from Project Settings > API
3. Set up the database schema using the SQL scripts in `.kiro/specs/mvp-implementation/design.md`
4. Enable Row-Level Security (RLS) policies

## Verification

### Test Frontend

```bash
cd frontend
npm run dev
```

Visit: http://localhost:3000

### Test Backend

```bash
cd backend
uvicorn app.main:app --reload
```

Visit: http://localhost:8000
API Docs: http://localhost:8000/api/docs

### Test Redis

```bash
redis-cli ping
# Should return: PONG
```

## Development Workflow

### Frontend

- **Dev server**: `npm run dev`
- **Build**: `npm run build`
- **Lint**: `npm run lint`

### Backend

- **Dev server**: `uvicorn app.main:app --reload`
- **Tests**: `pytest`
- **Format**: `black app/`
- **Lint**: `ruff check app/`

### Full Stack

1. Start Redis: `redis-server`
2. Start Backend: `cd backend && uvicorn app.main:app --reload`
3. Start Celery: `cd backend && celery -A app.tasks.celery worker --loglevel=info`
4. Start Frontend: `cd frontend && npm run dev`

## Troubleshooting

### Frontend Issues

**Node modules errors:**
```bash
rm -rf node_modules package-lock.json
npm install
```

**Build errors:**
```bash
npm run build
# Check the error messages and fix TypeScript errors
```

### Backend Issues

**Import errors:**
```bash
# Make sure you're in the virtual environment
poetry shell  # or source venv/bin/activate
```

**Database connection errors:**
- Verify Supabase credentials in `.env`
- Check network connectivity

**Redis connection errors:**
- Ensure Redis is running: `redis-cli ping`
- Check Redis URL in `.env`

### Celery Issues

**Worker not starting:**
- Ensure Redis is running
- Check Celery configuration in `.env`
- Try: `celery -A app.tasks.celery worker --loglevel=debug`

## Next Steps

1. Set up Supabase database schema
2. Implement authentication endpoints
3. Create business onboarding form
4. Implement enrichment service
5. Build lead generation scrapers
6. Create CRM interface

See `tasks.md` for detailed implementation tasks.
