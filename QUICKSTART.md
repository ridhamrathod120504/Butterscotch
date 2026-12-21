# Quick Start Guide: AI Lead Gen SaaS

**Ready to build? Start here.** 🚀

---

## ✅ Tech Stack (Finalized)

**Frontend:** Next.js 15 + React 19 + TypeScript + Tailwind CSS  
**Backend:** Python 3.12 + FastAPI + Celery  
**Database:** Supabase (PostgreSQL)  
**Queue:** Redis  
**Hosting:** Vercel (frontend) + DigitalOcean ($12/month backend)  

**Monthly Cost:** $12 for MVP

---

## 📋 Prerequisites

Before you start, make sure you have:

- [x] **Node.js 20 LTS** - https://nodejs.org/
- [x] **Python 3.12** - https://www.python.org/downloads/
- [x] **pnpm** - `npm install -g pnpm`
- [x] **Poetry** (Python package manager) - `pip install poetry`
- [x] **Docker Desktop** - https://www.docker.com/products/docker-desktop/
- [x] **Git** - https://git-scm.com/

**Accounts needed:**
- [x] **GitHub** - For code hosting
- [x] **Supabase** - https://supabase.com (free tier)
- [x] **OpenAI** - https://platform.openai.com (pay-as-you-go)
- [x] **Vercel** - https://vercel.com (free tier)
- [x] **DigitalOcean** - https://digitalocean.com ($12/month droplet)

---

## 🚀 Setup Steps

### Step 1: Create Project Structure

```bash
# Create main directory
mkdir freedom-ai-leadgen
cd freedom-ai-leadgen

# Initialize Git
git init
echo "node_modules\n__pycache__\n.env\n*.pyc\nvenv\n.venv" > .gitignore

# Create directories
mkdir frontend backend

# This is your monorepo structure:
# freedom-ai-leadgen/
# ├── frontend/     (Next.js)
# ├── backend/      (FastAPI)
# └── README.md
```

---

### Step 2: Setup Backend (FastAPI)

```bash
cd backend

# Initialize Poetry project
poetry init --no-interaction

# Add dependencies
poetry add fastapi uvicorn[standard] pydantic pydantic-settings
poetry add supabase asyncpg sqlalchemy
poetry add celery redis flower
poetry add playwright beautifulsoup4 lxml httpx fake-useragent
poetry add openai tiktoken
poetry add python-jose[cryptography] passlib[bcrypt] python-multipart
poetry add python-socketio aioredis

# Dev dependencies
poetry add --group dev pytest pytest-asyncio pytest-cov black ruff mypy

# Install Playwright browsers
poetry run playwright install chromium

# Create project structure
mkdir -p app/{api/v1,models,schemas,services,scrapers,tasks,db,utils}
touch app/__init__.py
touch app/main.py
touch app/config.py
```

**Copy the FastAPI app structure from TECH-STACK.md into these files**

---

### Step 3: Setup Frontend (Next.js)

```bash
cd ../frontend

# Create Next.js project
pnpm create next-app@latest . --typescript --tailwind --app --src-dir --import-alias "@/*"

# Add dependencies
pnpm add zustand @tanstack/react-query socket.io-client
pnpm add lucide-react framer-motion
pnpm add react-hook-form zod @hookform/resolvers
pnpm add date-fns

# Add shadcn/ui
pnpm dlx shadcn-ui@latest init

# Install some components
pnpm dlx shadcn-ui@latest add button input card dialog form table
```

**Project structure:**
```
frontend/
├── src/
│   ├── app/              # Next.js App Router
│   │   ├── (auth)/
│   │   │   ├── login/
│   │   │   └── signup/
│   │   ├── (dashboard)/
│   │   │   ├── businesses/
│   │   │   ├── leads/
│   │   │   └── settings/
│   │   ├── layout.tsx
│   │   └── page.tsx
│   ├── components/
│   │   ├── ui/           # shadcn components
│   │   ├── dashboard/
│   │   └── forms/
│   ├── lib/
│   │   ├── api.ts        # API client
│   │   └── utils.ts
│   └── stores/
│       ├── authStore.ts
│       └── leadsStore.ts
```

---

### Step 4: Setup Supabase

1. Go to https://supabase.com
2. Create new project (choose region: Singapore or closest to India)
3. Wait 2 mins for provisioning
4. Go to **Project Settings** → **API**
5. Copy:
   - Project URL (e.g., `https://xyz.supabase.co`)
   - Anon/Public Key (e.g., `eyJhbG...`)

6. Go to **SQL Editor**, run the schema from `TECH-STACK.md`:

```sql
-- Copy the entire database schema from TECH-STACK.md
-- Create tables: workspaces, businesses, leads, etc.
```

7. Enable Row Level Security (RLS) policies

---

### Step 5: Setup Environment Variables

**Backend `.env`:**
```bash
cd backend
touch .env
```

```env
# .env
APP_NAME=Lead Gen SaaS
DEBUG=true

# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key

# Redis
REDIS_URL=redis://localhost:6379/0

# OpenAI
OPENAI_API_KEY=sk-...

# JWT
JWT_SECRET_KEY=your-secret-key-here-generate-with-openssl-rand-hex-32
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS
CORS_ORIGINS=["http://localhost:3000"]
```

**Frontend `.env.local`:**
```bash
cd ../frontend
touch .env.local
```

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
```

---

### Step 6: Setup Docker Compose (For Local Development)

**Root directory `docker-compose.yml`:**

```yaml
version: '3.8'

services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  redis_data:
```

```bash
# Start Redis
docker-compose up -d
```

---

### Step 7: Run Backend Locally

```bash
cd backend

# Start FastAPI server
poetry run uvicorn app.main:app --reload --port 8000

# In another terminal, start Celery worker
poetry run celery -A app.celery_app worker --loglevel=info

# In another terminal, start Flower (optional, for monitoring)
poetry run celery -A app.celery_app flower --port=5555
```

**Test API:**
- Swagger docs: http://localhost:8000/api/docs
- Health check: http://localhost:8000/health
- Flower UI: http://localhost:5555

---

### Step 8: Run Frontend Locally

```bash
cd frontend

# Start Next.js dev server
pnpm dev
```

**Test frontend:**
- Open: http://localhost:3000

---

## 🧪 Testing the Setup

### 1. Test Backend API

```bash
# Test health endpoint
curl http://localhost:8000/health

# Should return: {"status":"healthy"}
```

### 2. Test Database Connection

Create a test endpoint in `backend/app/main.py`:

```python
@app.get("/test-db")
async def test_db():
    from app.db.supabase import supabase
    result = supabase.table("workspaces").select("*").limit(1).execute()
    return {"success": True, "data": result.data}
```

Visit: http://localhost:8000/test-db

### 3. Test Celery Task

Create a test task in `backend/app/tasks/test_tasks.py`:

```python
from app.celery_app import celery_app
import time

@celery_app.task
def test_task(message: str):
    time.sleep(5)  # Simulate long-running task
    return f"Task completed: {message}"
```

Test it:
```python
from app.tasks.test_tasks import test_task

# Trigger task
result = test_task.delay("Hello from Celery!")
print(f"Task ID: {result.id}")

# Check result (after 5 seconds)
print(f"Result: {result.get()}")
```

---

## 📦 Next Steps

Now that your environment is set up:

### Week 1: Foundation
- [ ] Implement user authentication (Supabase Auth)
- [ ] Create basic user dashboard (empty state)
- [ ] Set up API routes structure
- [ ] Deploy to staging (Vercel + DigitalOcean)

### Week 2: Step 1 - Onboarding
- [ ] Build onboarding form UI
- [ ] Implement business profile storage
- [ ] Build web scraping service (start with one source)
- [ ] Integrate OpenAI for data extraction
- [ ] Test with 5 real businesses

### Week 3-4: Step 2A - Lead Gen Strategy
- [ ] Implement LLM strategy generation
- [ ] Build settings popup UI
- [ ] Test with different business types

### Week 5-7: Step 2B - Scrapers
- [ ] Build Google Maps scraper
- [ ] Build JustDial scraper
- [ ] Build IndiaMART scraper
- [ ] Implement validation pipeline
- [ ] Test scraping 100 leads

### Week 8-9: Step 2C - CRM
- [ ] Build CRM list view
- [ ] Build CRM detail view
- [ ] Implement search/filter
- [ ] Add export functionality

### Week 10: Job Queue & Real-Time
- [ ] Connect Celery tasks
- [ ] Implement WebSocket updates
- [ ] Build progress UI
- [ ] Handle errors gracefully

### Week 11-12: Testing & Polish
- [ ] Write tests (unit + integration)
- [ ] Manual testing with beta users
- [ ] Fix bugs
- [ ] Polish UX

### Week 13: Beta Launch
- [ ] Deploy to production
- [ ] Invite 20 beta users
- [ ] Collect feedback
- [ ] Iterate

---

## 🐛 Troubleshooting

### "Module not found" errors (Python)
```bash
cd backend
poetry install  # Reinstall dependencies
poetry shell    # Activate virtual environment
```

### "Command not found: pnpm"
```bash
npm install -g pnpm
```

### Playwright installation fails
```bash
cd backend
poetry run playwright install-deps  # Install system dependencies
poetry run playwright install chromium
```

### Redis connection refused
```bash
docker-compose up -d  # Make sure Redis is running
docker-compose ps     # Check status
```

### Supabase connection fails
- Check your `.env` file has correct `SUPABASE_URL` and `SUPABASE_KEY`
- Make sure you're using the **anon key**, not the service role key
- Check Supabase project is not paused (free tier auto-pauses after 1 week inactivity)

### CORS errors in browser
- Make sure `CORS_ORIGINS` in backend `.env` includes `http://localhost:3000`
- Check FastAPI CORS middleware is configured correctly in `main.py`

---

## 📚 Documentation Reference

**Full specs:**
- Overall plan: `.agents/design/IMPLEMENTATION-ROADMAP.md`
- Step 1 (Onboarding): `.agents/design/onboarding-prd.md`
- Step 2 (Lead Gen): `.agents/design/lead-generation-prd.md`
- Tech stack details: `.agents/design/TECH-STACK.md`
- Vision & requirements: `PROJECT.md`

**External docs:**
- Next.js: https://nextjs.org/docs
- FastAPI: https://fastapi.tiangolo.com
- Supabase: https://supabase.com/docs
- Celery: https://docs.celeryq.dev
- Playwright: https://playwright.dev/python/

---

## 💡 Tips

1. **Start small:** Build one feature at a time, test it, then move on
2. **Use the docs:** FastAPI and Next.js have excellent documentation
3. **Test early:** Don't wait till the end to test scrapers - test each one as you build it
4. **Manual first:** Scrape 50 leads manually before automating (validate data sources)
5. **Cost tracking:** Log every OpenAI API call and scraper run to track costs
6. **Ask for help:** Join FastAPI Discord, Next.js Discord, or Reddit communities

---

## ✅ Ready to Build!

You now have:
- [x] Complete tech stack finalized
- [x] Development environment ready
- [x] Database schema designed
- [x] API structure planned
- [x] Frontend components mapped
- [x] Job queue configured
- [x] Deployment strategy ready

**Let's build this! 🚀**

Questions? Need help? Just ask!
