# Technical Stack & Architecture

**Version:** 1.0  
**Status:** FINALIZED  
**Last Updated:** 2026-12-13  

---

## 🎯 Stack Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     FRONTEND TIER                            │
│  Next.js 15 + React 19 + TypeScript + Tailwind CSS         │
│  Deployed on: Vercel (Free Tier)                           │
└────────────────────┬────────────────────────────────────────┘
                     │ HTTPS/REST API + WebSocket
                     ↓
┌─────────────────────────────────────────────────────────────┐
│                     BACKEND TIER                             │
│  FastAPI + Python 3.12 + Uvicorn                           │
│  Deployed on: DigitalOcean Bangalore ($12/month)           │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │   FastAPI    │  │    Celery    │  │    Redis     │    │
│  │   Server     │  │   Workers    │  │   (Queue +   │    │
│  │   (API)      │  │  (Scrapers)  │  │    Cache)    │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
└────────────────────┬────────────────────────────────────────┘
                     │
      ┌──────────────┼──────────────┬──────────────┐
      ↓              ↓               ↓              ↓
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐
│ Supabase │  │ OpenAI   │  │Cloudflare│  │  External    │
│(Postgres)│  │   API    │  │    R2    │  │Data Sources  │
│  (Free)  │  │(GPT-4o-m)│  │ (Files)  │  │(Maps, Dial,  │
│          │  │          │  │          │  │ IndiaMART)   │
└──────────┘  └──────────┘  └──────────┘  └──────────────┘
```

**Total Monthly Cost (MVP):** $12/month
- Frontend: $0 (Vercel free tier)
- Backend: $12 (DigitalOcean Bangalore droplet)
- Database: $0 (Supabase free tier: 500MB, 50K users)
- File Storage: $0 (Local storage on VPS for MVP)
- OpenAI: Pay-as-you-go (~$0.03 per customer)

---

## 📦 Detailed Component Breakdown

### 1. Frontend Stack

#### Core Framework
```json
{
  "framework": "Next.js 15.0+",
  "react": "19.0+",
  "typescript": "5.3+",
  "node": "20 LTS"
}
```

**Why Next.js 15?**
- **App Router:** New paradigm, better performance
- **Server Components:** Reduce JS bundle size
- **Server Actions:** No need for separate API routes for simple mutations
- **Automatic code splitting:** Faster page loads
- **Image optimization:** Built-in `next/image`
- **TypeScript:** First-class support
- **Fast Refresh:** Instant feedback during dev

#### UI & Styling
```json
{
  "styling": "Tailwind CSS 4.0",
  "components": "shadcn/ui (Radix UI primitives)",
  "icons": "lucide-react",
  "animations": "framer-motion"
}
```

**shadcn/ui Benefits:**
- Copy-paste components (not npm package) = full control
- Beautiful, accessible (Radix UI underneath)
- Customizable with Tailwind
- TypeScript support

**Component Library Structure:**
```
src/
├── components/
│   ├── ui/              # shadcn/ui components
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── dialog.tsx
│   │   └── ...
│   ├── dashboard/       # Feature components
│   │   ├── LeadsList.tsx
│   │   ├── LeadCard.tsx
│   │   └── GenerateLeadsButton.tsx
│   └── forms/
│       ├── OnboardingForm.tsx
│       └── LeadGenSettings.tsx
```

#### State Management
```json
{
  "global_state": "Zustand",
  "server_state": "TanStack Query (React Query)",
  "forms": "React Hook Form + Zod"
}
```

**Why Zustand over Redux?**
- Simpler API (no boilerplate)
- Smaller bundle size (~1KB vs 11KB)
- No Context Provider hell
- TypeScript-friendly

**Example Zustand Store:**
```typescript
// stores/authStore.ts
import { create } from 'zustand'

interface AuthState {
  user: User | null
  token: string | null
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  login: async (email, password) => {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    })
    const data = await response.json()
    set({ user: data.user, token: data.token })
  },
  logout: () => set({ user: null, token: null })
}))
```

#### Real-Time Updates
```json
{
  "websocket": "Socket.io-client 4.6+",
  "protocol": "WebSocket with fallbacks"
}
```

**Usage:**
```typescript
// hooks/useLeadGenProgress.ts
import { useEffect, useState } from 'react'
import { io } from 'socket.io-client'

export function useLeadGenProgress(jobId: string) {
  const [progress, setProgress] = useState(0)
  const [status, setStatus] = useState('pending')
  
  useEffect(() => {
    const socket = io(process.env.NEXT_PUBLIC_WS_URL)
    
    socket.emit('subscribe_job', jobId)
    
    socket.on('job_progress', (data) => {
      setProgress(data.progress)
      setStatus(data.status)
    })
    
    return () => socket.disconnect()
  }, [jobId])
  
  return { progress, status }
}
```

#### Package Manager
```json
{
  "package_manager": "pnpm",
  "version": "8.0+"
}
```

**Why pnpm?**
- 2-3x faster than npm
- Saves disk space (hard links)
- Strict by default (no phantom dependencies)

---

### 2. Backend Stack

#### Core Framework
```python
# requirements.txt (using Poetry)
fastapi = "^0.109.0"
uvicorn = { extras = ["standard"], version = "^0.27.0" }
python = "^3.12"
```

**Project Structure:**
```
backend/
├── app/
│   ├── main.py                 # FastAPI app entry
│   ├── config.py               # Settings (env vars)
│   ├── dependencies.py         # Dependency injection
│   │
│   ├── api/
│   │   ├── v1/
│   │   │   ├── auth.py         # /api/v1/auth/*
│   │   │   ├── businesses.py   # /api/v1/businesses/*
│   │   │   ├── leads.py        # /api/v1/leads/*
│   │   │   └── jobs.py         # /api/v1/jobs/*
│   │   └── dependencies.py
│   │
│   ├── models/                 # Pydantic models
│   │   ├── business.py
│   │   ├── lead.py
│   │   └── user.py
│   │
│   ├── schemas/                # API request/response schemas
│   │   ├── business.py
│   │   └── lead.py
│   │
│   ├── services/               # Business logic
│   │   ├── auth_service.py
│   │   ├── enrichment_service.py
│   │   ├── lead_generation_service.py
│   │   └── llm_service.py
│   │
│   ├── scrapers/               # Web scraping modules
│   │   ├── base_scraper.py
│   │   ├── google_maps_scraper.py
│   │   ├── justdial_scraper.py
│   │   └── indiamart_scraper.py
│   │
│   ├── tasks/                  # Celery tasks
│   │   ├── enrichment_tasks.py
│   │   └── scraping_tasks.py
│   │
│   ├── db/
│   │   ├── supabase.py        # Supabase client
│   │   └── redis.py           # Redis client
│   │
│   └── utils/
│       ├── validation.py
│       ├── security.py
│       └── logging.py
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml            # Poetry config
```

#### Key Libraries

**API & Server:**
```python
fastapi = "^0.109.0"           # Web framework
uvicorn[standard] = "^0.27.0"  # ASGI server
pydantic = "^2.5.0"            # Data validation
pydantic-settings = "^2.1.0"   # Settings management
```

**Database & ORM:**
```python
supabase = "^2.3.0"            # Supabase client
asyncpg = "^0.29.0"            # Async PostgreSQL driver
sqlalchemy = "^2.0.25"         # ORM (if needed)
```

**Job Queue:**
```python
celery = "^5.3.4"              # Task queue
redis = "^5.0.1"               # Message broker + cache
flower = "^2.0.1"              # Celery monitoring UI
```

**Scraping:**
```python
playwright = "^1.41.0"         # Browser automation
beautifulsoup4 = "^4.12.0"     # HTML parsing
lxml = "^5.1.0"                # Fast XML/HTML parser
httpx = "^0.26.0"              # Async HTTP client
fake-useragent = "^1.4.0"      # User agent rotation
```

**LLM & AI:**
```python
openai = "^1.10.0"             # OpenAI API
tiktoken = "^0.5.2"            # Token counting
instructor = "^0.4.0"          # Structured LLM outputs
```

**Auth & Security:**
```python
python-jose[cryptography] = "^3.3.0"  # JWT tokens
passlib[bcrypt] = "^1.7.4"            # Password hashing
python-multipart = "^0.0.6"           # File uploads
```

**Real-Time:**
```python
python-socketio = "^5.11.0"    # WebSocket server
aioredis = "^2.0.1"            # Async Redis (for Socket.io)
```

**Testing:**
```python
pytest = "^7.4.4"
pytest-asyncio = "^0.23.3"
pytest-cov = "^4.1.0"
httpx = "^0.26.0"              # For testing API
```

**Dev Tools:**
```python
black = "^23.12.1"             # Code formatter
ruff = "^0.1.11"               # Fast linter
mypy = "^1.8.0"                # Static type checker
```

#### FastAPI App Structure

**main.py:**
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import auth, businesses, leads, jobs
from app.config import settings

app = FastAPI(
    title="Lead Gen SaaS API",
    version="1.0.0",
    docs_url="/api/docs"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(businesses.router, prefix="/api/v1/businesses", tags=["businesses"])
app.include_router(leads.router, prefix="/api/v1/leads", tags=["leads"])
app.include_router(jobs.router, prefix="/api/v1/jobs", tags=["jobs"])

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
```

**config.py (Environment Variables):**
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # App
    APP_NAME: str = "Lead Gen SaaS"
    DEBUG: bool = False
    
    # Database
    SUPABASE_URL: str
    SUPABASE_KEY: str
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # OpenAI
    OPENAI_API_KEY: str
    
    # Auth
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    
    # File Storage
    CLOUDFLARE_R2_ACCESS_KEY: str = ""
    CLOUDFLARE_R2_SECRET_KEY: str = ""
    CLOUDFLARE_R2_BUCKET: str = ""
    
    class Config:
        env_file = ".env"

settings = Settings()
```

---

### 3. Database (Supabase PostgreSQL)

#### Schema Design

**Core Tables:**
```sql
-- Users (managed by Supabase Auth)
-- auth.users table (automatically created)

-- Workspaces (multi-tenancy)
CREATE TABLE workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(255) NOT NULL,
  owner_id UUID REFERENCES auth.users(id),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

-- Workspace members
CREATE TABLE workspace_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE,
  role VARCHAR(50) DEFAULT 'member', -- 'owner', 'admin', 'member', 'viewer'
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(workspace_id, user_id)
);

-- Businesses (from Step 1)
CREATE TABLE businesses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  
  -- Core fields
  company_name VARCHAR(255) NOT NULL,
  industry VARCHAR(100),
  sub_industry VARCHAR(100),
  company_size VARCHAR(50),
  geographic_focus JSONB,
  
  -- URLs
  website_url VARCHAR(500),
  linkedin_url VARCHAR(500),
  social_urls JSONB,
  
  -- Business details
  primary_offerings JSONB,
  value_proposition TEXT,
  pricing_model JSONB,
  
  -- Target customer
  customer_type VARCHAR(20),
  target_industries JSONB,
  target_demographics JSONB,
  customer_pain_points JSONB,
  
  -- Lead gen context
  current_lead_sources JSONB,
  ideal_lead_profile TEXT,
  monthly_lead_target INTEGER,
  
  -- Additional
  competitors JSONB,
  unique_selling_points JSONB,
  tone_of_voice VARCHAR(50),
  
  -- Metadata
  enrichment_status VARCHAR(50) DEFAULT 'pending',
  quality_score INTEGER,
  confidence_scores JSONB,
  
  -- Timestamps
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  enriched_at TIMESTAMP
);

CREATE INDEX idx_businesses_workspace ON businesses(workspace_id);
CREATE INDEX idx_businesses_status ON businesses(enrichment_status);

-- Leads (from Step 2)
CREATE TABLE leads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE,
  
  -- Contact info
  company_name VARCHAR(255) NOT NULL,
  contact_person_name VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(50),
  
  -- Additional info
  website VARCHAR(500),
  linkedin_url VARCHAR(500),
  facebook_url VARCHAR(500),
  instagram_handle VARCHAR(100),
  address TEXT,
  city VARCHAR(100),
  state VARCHAR(100),
  country VARCHAR(100) DEFAULT 'India',
  
  -- Business details
  industry VARCHAR(100),
  company_size VARCHAR(50),
  annual_revenue_estimate VARCHAR(50),
  
  -- Lead scoring
  lead_score INTEGER CHECK (lead_score >= 0 AND lead_score <= 100),
  lead_tier VARCHAR(20), -- 'hot', 'warm', 'cold'
  data_completeness INTEGER,
  
  -- Validation
  email_valid BOOLEAN DEFAULT FALSE,
  phone_valid BOOLEAN DEFAULT FALSE,
  website_active BOOLEAN DEFAULT FALSE,
  
  -- Source
  source VARCHAR(50),
  source_url TEXT,
  generation_batch_id UUID,
  
  -- CRM pipeline
  pipeline_stage VARCHAR(50) DEFAULT 'new',
  assigned_to UUID REFERENCES auth.users(id),
  
  -- Outreach tracking
  last_contacted_at TIMESTAMP,
  contact_count INTEGER DEFAULT 0,
  last_contact_method VARCHAR(50),
  notes TEXT,
  
  -- Deduplication
  fingerprint VARCHAR(32) UNIQUE NOT NULL,
  
  -- Timestamps
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  validated_at TIMESTAMP,
  
  -- Full-text search
  search_vector tsvector GENERATED ALWAYS AS (
    to_tsvector('english', 
      coalesce(company_name, '') || ' ' || 
      coalesce(contact_person_name, '') || ' ' ||
      coalesce(industry, '')
    )
  ) STORED
);

CREATE INDEX idx_leads_business ON leads(business_id);
CREATE INDEX idx_leads_pipeline ON leads(pipeline_stage);
CREATE INDEX idx_leads_score ON leads(lead_score DESC);
CREATE INDEX idx_leads_fingerprint ON leads(fingerprint);
CREATE INDEX idx_leads_search ON leads USING GIN(search_vector);

-- Lead generation batches
CREATE TABLE lead_generation_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE,
  
  -- Job details
  status VARCHAR(50) DEFAULT 'pending',
  strategy_used JSONB,
  settings_used JSONB,
  
  -- Results
  total_leads_found INTEGER DEFAULT 0,
  total_leads_valid INTEGER DEFAULT 0,
  total_leads_stored INTEGER DEFAULT 0,
  average_lead_score DECIMAL(5,2),
  
  -- Performance
  started_at TIMESTAMP,
  completed_at TIMESTAMP,
  duration_seconds INTEGER,
  cost_usd DECIMAL(10,4),
  
  -- Errors
  errors JSONB,
  
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_batches_business ON lead_generation_batches(business_id);
CREATE INDEX idx_batches_status ON lead_generation_batches(status);

-- Lead generation settings
CREATE TABLE lead_generation_settings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE,
  
  -- Settings
  target_lead_count INTEGER DEFAULT 100,
  schedule_type VARCHAR(20) DEFAULT 'manual',
  schedule_time TIME,
  schedule_day VARCHAR(20),
  next_run_at TIMESTAMP,
  
  -- Filters
  geographic_filters JSONB,
  industry_inclusions JSONB,
  industry_exclusions JSONB,
  company_exclusions JSONB,
  
  -- Quality
  minimum_lead_score INTEGER DEFAULT 60,
  require_email BOOLEAN DEFAULT TRUE,
  require_phone BOOLEAN DEFAULT TRUE,
  require_linkedin BOOLEAN DEFAULT FALSE,
  exclude_duplicates BOOLEAN DEFAULT TRUE,
  
  -- LLM strategy
  generated_strategy JSONB,
  
  -- Timestamps
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  
  UNIQUE(business_id)
);
```

#### Supabase Integration

**Python Client:**
```python
# app/db/supabase.py
from supabase import create_client, Client
from app.config import settings

supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

# Usage in services
async def get_business(business_id: str):
    response = supabase.table("businesses").select("*").eq("id", business_id).execute()
    return response.data[0] if response.data else None
```

**Row-Level Security (RLS):**
```sql
-- Enable RLS
ALTER TABLE businesses ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only access their workspace's data
CREATE POLICY workspace_isolation ON businesses
  FOR ALL
  USING (
    workspace_id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid()
    )
  );

CREATE POLICY workspace_isolation ON leads
  FOR ALL
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid()
      )
    )
  );
```

---

### 4. Job Queue (Celery + Redis)

#### Celery Configuration

**celery_app.py:**
```python
from celery import Celery
from app.config import settings

celery_app = Celery(
    "lead_gen_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3000,  # 50 mins soft limit
)
```

**Example Task:**
```python
# app/tasks/scraping_tasks.py
from celery import Task
from app.celery_app import celery_app
from app.scrapers.google_maps_scraper import GoogleMapsScraper
import socketio

sio = socketio.AsyncClient()

class CallbackTask(Task):
    """Base task with progress callbacks"""
    
    def on_success(self, retval, task_id, args, kwargs):
        # Notify via WebSocket
        pass
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        # Log error, notify user
        pass

@celery_app.task(base=CallbackTask, bind=True)
def scrape_google_maps(self, job_id: str, query: dict):
    """Scrape Google Maps for leads"""
    
    scraper = GoogleMapsScraper(config={})
    
    # Update progress
    self.update_state(
        state='PROGRESS',
        meta={'progress': 10, 'message': 'Starting Google Maps scrape...'}
    )
    
    # Execute scraping
    leads = await scraper.search(query)
    
    # Update progress
    self.update_state(
        state='PROGRESS',
        meta={'progress': 100, 'message': f'Found {len(leads)} leads'}
    )
    
    return leads
```

**Running Workers:**
```bash
# Start Celery worker
celery -A app.celery_app worker --loglevel=info --concurrency=4

# Start Flower (monitoring UI)
celery -A app.celery_app flower --port=5555
```

**Monitoring:**
- Flower UI: http://localhost:5555
- See tasks, progress, errors, worker stats

---

### 5. Scraping Infrastructure

#### Playwright Setup

**Installation:**
```bash
pip install playwright
playwright install chromium  # Downloads Chromium browser
```

**Docker Support:**
```dockerfile
# Dockerfile
FROM python:3.12-slim

# Install Playwright dependencies
RUN apt-get update && apt-get install -y \
    libnss3 \
    libnspr4 \
    libdbus-1-3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2

RUN pip install playwright
RUN playwright install chromium
```

#### Scraper Example (Revisited)

```python
# app/scrapers/google_maps_scraper.py
from playwright.async_api import async_playwright
from .base_scraper import BaseScraper

class GoogleMapsScraper(BaseScraper):
    
    async def search(self, query: dict) -> list[dict]:
        leads = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-dev-shm-usage']
            )
            
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) ...',
                viewport={'width': 1920, 'height': 1080}
            )
            
            page = await context.new_page()
            
            # Scrape logic here...
            
            await browser.close()
        
        return leads
```

---

### 6. Deployment Setup

#### Docker Compose (Local Development)

**docker-compose.yml:**
```yaml
version: '3.8'

services:
  # Backend API
  api:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - SUPABASE_KEY=${SUPABASE_KEY}
      - REDIS_URL=redis://redis:6379/0
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      - redis
    volumes:
      - ./backend:/app
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  # Celery Worker
  worker:
    build: ./backend
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - REDIS_URL=redis://redis:6379/0
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      - redis
    volumes:
      - ./backend:/app
    command: celery -A app.celery_app worker --loglevel=info

  # Redis (Queue + Cache)
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  # Flower (Celery Monitoring)
  flower:
    build: ./backend
    ports:
      - "5555:5555"
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
    command: celery -A app.celery_app flower --port=5555

volumes:
  redis_data:
```

#### Production Deployment (DigitalOcean)

**Setup Script:**
```bash
#!/bin/bash
# deploy.sh

# 1. SSH into droplet
ssh root@your-droplet-ip

# 2. Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# 3. Install Docker Compose
apt install docker-compose

# 4. Clone repo
git clone https://github.com/yourusername/lead-gen-saas.git
cd lead-gen-saas

# 5. Set environment variables
cp .env.example .env
nano .env  # Fill in secrets

# 6. Start services
docker-compose -f docker-compose.prod.yml up -d

# 7. Check logs
docker-compose logs -f
```

**docker-compose.prod.yml:**
```yaml
version: '3.8'

services:
  api:
    build: ./backend
    restart: always
    ports:
      - "8000:8000"
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - REDIS_URL=redis://redis:6379/0
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

  worker:
    build: ./backend
    restart: always
    environment:
      - REDIS_URL=redis://redis:6379/0
    command: celery -A app.celery_app worker --concurrency=4

  redis:
    image: redis:7-alpine
    restart: always
    volumes:
      - redis_data:/data

volumes:
  redis_data:
```

**Nginx Reverse Proxy:**
```nginx
# /etc/nginx/sites-available/lead-gen-api
server {
    listen 80;
    server_name api.yourdom main.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # WebSocket support
    location /socket.io/ {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

---

### 7. Frontend Deployment (Vercel)

**vercel.json:**
```json
{
  "buildCommand": "pnpm build",
  "devCommand": "pnpm dev",
  "installCommand": "pnpm install",
  "framework": "nextjs",
  "env": {
    "NEXT_PUBLIC_API_URL": "https://api.yourdomain.com",
    "NEXT_PUBLIC_WS_URL": "wss://api.yourdomain.com"
  }
}
```

**Deployment:**
```bash
# Install Vercel CLI
npm i -g vercel

# Deploy
cd frontend
vercel --prod
```

---

## 🔐 Security Checklist

- [x] **Environment Variables:** Never commit `.env` files
- [x] **API Keys:** Rotate regularly, use separate keys for dev/prod
- [x] **JWT Tokens:** HttpOnly cookies, short expiry (30 mins)
- [x] **Rate Limiting:** 100 req/min per user, 1000 req/min per workspace
- [x] **Input Validation:** Pydantic models for all API inputs
- [x] **SQL Injection:** Use parameterized queries (Supabase handles this)
- [x] **XSS:** React escapes by default, no `dangerouslySetInnerHTML`
- [x] **CORS:** Whitelist only your frontend domain
- [x] **HTTPS:** Enforce in production (Vercel + Nginx)
- [x] **Supabase RLS:** Row-level security policies enabled

---

## 📊 Monitoring & Logging

**What to Monitor:**
1. **API Uptime:** Use UptimeRobot (free, 50 monitors)
2. **Error Tracking:** Sentry (free tier: 5K errors/month)
3. **Job Success Rate:** Track in database, alert if <90%
4. **Scraper Health:** Monitor each scraper's success rate
5. **Cost per Lead:** Track OpenAI + proxy costs
6. **Response Times:** FastAPI middleware logging

**Logging Setup:**
```python
# app/utils/logging.py
import logging
from logging.handlers import RotatingFileHandler

logger = logging.getLogger("lead_gen")
logger.setLevel(logging.INFO)

# File handler (rotate every 10MB, keep 5 backups)
handler = RotatingFileHandler("logs/app.log", maxBytes=10*1024*1024, backupCount=5)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

# Usage
logger.info("Lead generation job started", extra={"job_id": job_id})
logger.error("Scraper failed", extra={"source": "google_maps", "error": str(e)})
```

---

## 🎯 Summary: Why This Stack?

**Next.js + FastAPI + Supabase + Celery**

✅ **Fast Development:** Modern tools, great DX  
✅ **Low Cost:** $12/month for MVP  
✅ **Scalable:** Can grow to 1000s of users  
✅ **Python for AI:** Best ecosystem for LLMs, scraping  
✅ **TypeScript for Safety:** Catch errors at compile time  
✅ **Managed Services:** Supabase handles auth, DB, backups  
✅ **Battle-Tested:** Each component used by thousands of companies  

**You can start building TODAY.** 🚀
