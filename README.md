# Freedom AI - Lead Gen SaaS Platform

**AI-powered lead generation and outreach automation for Indian businesses.**

> Replace 4-5 manual workers with full automation. Low cost, zero headache.

---

## 🎯 What We're Building

An AI SaaS platform that automatically:
1. **Captures business information** (Step 1) - Intelligent onboarding with web enrichment
2. **Generates qualified leads** (Step 2) - Multi-source scraping with quality validation
3. **Automates outreach** (Step 3 - Coming) - AI voice calls, emails, WhatsApp
4. **Manages everything in CRM** - Full pipeline tracking and team collaboration

**Target Market:** Indian businesses (small to enterprise)

**Selling Points:**
- 🚀 Fully automated (no manual work)
- 💰 Low cost (replace 4-5 people)
- ⏱️ Minimal time investment
- 🎯 High-quality leads (60-100 score)

---

## 📊 Current Status

**✅ FINALIZED:**
- Step 1: Business Onboarding & Enrichment
- Step 2: Lead Generation Engine & CRM
- Tech stack decisions
- Architecture design
- Database schema
- Cost optimization strategy

**🚧 IN PROGRESS:**
- Setting up development environment

**📋 TODO:**
- Build Step 1 (Weeks 1-4)
- Build Step 2 (Weeks 5-10)
- Testing & polish (Weeks 11-12)
- Beta launch (Week 13)
- Step 3 planning (After beta validation)

---

## 🛠️ Tech Stack

**Frontend:**
- Next.js 15 + React 19 + TypeScript
- Tailwind CSS + shadcn/ui
- Zustand (state) + TanStack Query (data)
- Socket.io (real-time updates)

**Backend:**
- Python 3.12 + FastAPI
- Celery + Redis (job queue)
- Playwright + BeautifulSoup (scraping)
- OpenAI API (GPT-4o-mini)
- Socket.io (WebSocket server)

**Infrastructure:**
- Database: Supabase (Managed PostgreSQL)
- Frontend Hosting: Vercel (Free tier)
- Backend Hosting: DigitalOcean Bangalore ($12/month)
- File Storage: Cloudflare R2 or local VPS

**Monthly Cost:** $12 (MVP)

---

## 📁 Project Structure

```
freedom-ai-leadgen/
├── frontend/                   # Next.js application
│   ├── src/
│   │   ├── app/               # App Router (pages)
│   │   ├── components/        # React components
│   │   │   ├── ui/           # shadcn/ui components
│   │   │   ├── dashboard/    # Feature components
│   │   │   └── forms/        # Form components
│   │   ├── lib/              # Utilities, API client
│   │   └── stores/           # Zustand stores
│   └── package.json
│
├── backend/                    # FastAPI application
│   ├── app/
│   │   ├── api/v1/           # API endpoints
│   │   ├── models/           # Pydantic models
│   │   ├── schemas/          # Request/response schemas
│   │   ├── services/         # Business logic
│   │   ├── scrapers/         # Web scraping modules
│   │   │   ├── base_scraper.py
│   │   │   ├── google_maps_scraper.py
│   │   │   ├── justdial_scraper.py
│   │   │   └── indiamart_scraper.py
│   │   ├── tasks/            # Celery background tasks
│   │   ├── db/               # Database clients
│   │   ├── utils/            # Helper functions
│   │   └── main.py           # FastAPI app
│   ├── tests/
│   └── pyproject.toml
│
├── .agents/                    # Agent memory & documentation
│   ├── design/
│   │   ├── onboarding-prd.md           # Step 1 spec (84 pages)
│   │   ├── lead-generation-prd.md      # Step 2 spec (278 pages)
│   │   ├── TECH-STACK.md               # Tech details
│   │   └── IMPLEMENTATION-ROADMAP.md   # 12-week plan
│   ├── memory/
│   ├── tracking/
│   └── security/
│
├── docker-compose.yml
├── PROJECT.md                  # Single source of truth
├── QUICKSTART.md              # Setup guide
└── README.md                  # This file
```

---

## 🚀 Quick Start

### Prerequisites
- Node.js 20 LTS
- Python 3.12
- pnpm (`npm i -g pnpm`)
- Poetry (`pip install poetry`)
- Docker Desktop

### Setup

```bash
# 1. Clone repo (or create new)
mkdir freedom-ai-leadgen
cd freedom-ai-leadgen

# 2. Create directories
mkdir frontend backend

# 3. Setup backend
cd backend
poetry init
poetry add fastapi uvicorn supabase celery redis playwright openai
poetry install

# 4. Setup frontend
cd ../frontend
pnpm create next-app@latest . --typescript --tailwind --app
pnpm add zustand @tanstack/react-query socket.io-client

# 5. Start Redis
docker-compose up -d

# 6. Run backend
cd backend
poetry run uvicorn app.main:app --reload

# 7. Run frontend
cd frontend
pnpm dev
```

**See [QUICKSTART.md](./QUICKSTART.md) for detailed setup instructions.**

---

## 📖 Documentation

| Document | Description | Pages |
|----------|-------------|-------|
| [PROJECT.md](./PROJECT.md) | Single source of truth (vision + requirements) | - |
| [QUICKSTART.md](./QUICKSTART.md) | Setup guide (get started today) | - |
| [onboarding-prd.md](./.agents/design/onboarding-prd.md) | Step 1 complete specification | 84 |
| [lead-generation-prd.md](./.agents/design/lead-generation-prd.md) | Step 2 complete specification | 278 |
| [TECH-STACK.md](./.agents/design/TECH-STACK.md) | Technical architecture details | - |
| [IMPLEMENTATION-ROADMAP.md](./.agents/design/IMPLEMENTATION-ROADMAP.md) | 12-week development plan | - |

---

## 💡 Key Features

### Step 1: Business Onboarding & Enrichment ✅
- Smart onboarding form (standard + optional fields)
- Automatic web enrichment (scrape website, social, news)
- LLM-powered data extraction (structured output)
- Intelligent follow-up questions (max 1 round)
- 90%+ accuracy, <5 mins processing time

### Step 2: Lead Generation & CRM ✅
- **LLM Strategy Generation:** System decides what/how to scrape
- **Multi-Source Scraping:** Google Maps, JustDial, IndiaMART, LinkedIn, etc.
- **Quality Validation:** Email/phone verification, scoring (0-100)
- **Smart Deduplication:** Fingerprint-based matching
- **CRM Dashboard:** List view, detail view, search, filter, export
- **Real-Time Updates:** WebSocket progress during generation
- **Cost-Optimized:** <$1 per trial customer

### Step 3: Multi-Channel Outreach 🚧
*(Coming after Step 2 validation)*
- AI voice calling
- Email automation
- WhatsApp chatbots
- Follow-up scheduling

---

## 🎯 Success Metrics

**Technical:**
- Onboarding completion: >85%
- Data extraction accuracy: >90%
- Lead generation time: <30 mins for 100 leads
- Lead quality (avg score): >70
- Valid contact info: >90%
- Cost per trial customer: <$1.00

**Business:**
- Beta conversion rate: >20%
- User satisfaction: >80%
- Monthly churn: <10%

**Launch Goals (3 months):**
- 100 total users
- 30 paying customers
- $1500+ MRR

---

## 💰 Economics

### Cost Structure (Per Trial Customer)
```
VPS (shared):              $0.06
LLM calls (GPT-4o-mini):   $0.03
Proxies (if needed):       $0.20
Email validation:          $0.15
Buffer:                    $0.56
─────────────────────────────
TOTAL:                     $1.00
```

### Revenue Model (TBD)
- **Option A:** $50/month unlimited leads
- **Option B:** $0.01 per lead (pay-as-you-go)
- **Option C:** Tiered: $50 (500 leads), $100 (1500), $200 (unlimited)

**Unit Economics (assuming $50/month):**
- Cost per customer: $12 (server share) + $1 (lead gen) = $13/month
- Revenue: $50/month
- Profit: $37/month per customer
- Break-even: 1 customer
- Target: 100 customers = $3700/month profit

---

## 📅 Development Timeline

| Phase | Duration | Deliverable |
|-------|----------|-------------|
| **Phase 1:** Foundation | Weeks 1-2 | Setup, auth, dashboard |
| **Phase 2:** Step 1 (Onboarding) | Weeks 3-4 | Business enrichment working |
| **Phase 3:** Step 2A (Strategy) | Week 5 | LLM generates lead plans |
| **Phase 4:** Step 2B (Scrapers) | Weeks 6-8 | Multi-source scraping |
| **Phase 5:** Step 2C (CRM) | Weeks 9-10 | CRM fully functional |
| **Phase 6:** Step 2D (Jobs) | Week 11 | Real-time updates, queue |
| **Phase 7:** Testing | Week 12 | Bug fixes, polish |
| **Phase 8:** Beta Launch | Week 13 | 20 beta users live |
| **Phase 9:** Step 3 | Weeks 14-18 | Outreach automation |
| **Phase 10:** Public Launch | Week 19+ | Marketing, scaling |

**Current Phase:** Setting up development environment

---

## 🔐 Security

- ✅ Environment variables (never committed)
- ✅ JWT tokens (httpOnly cookies, 30min expiry)
- ✅ Rate limiting (100 req/min per user)
- ✅ Input validation (Pydantic)
- ✅ SQL injection prevention (parameterized queries)
- ✅ XSS prevention (React auto-escaping)
- ✅ CORS (whitelist frontend domain only)
- ✅ Supabase RLS (row-level security)
- ✅ HTTPS (enforced in production)

---

## 📊 Monitoring

**What We Track:**
- API uptime (UptimeRobot)
- Error rates (Sentry)
- Job success rates (custom dashboard)
- Scraper health per source
- Cost per lead (database tracking)
- User engagement metrics

---

## 🤝 Contributing

This is a solo/small team project for now. Once we launch beta, we may open source parts of it.

---

## 📄 License

Proprietary (for now)

---

## 👨‍💻 Author

Built by an AI engineer and coder who wants to automate lead generation for Indian businesses.

---

## 🚀 Let's Build This!

**Ready to start?** See [QUICKSTART.md](./QUICKSTART.md)

**Questions?** Check the docs in `.agents/design/`

**Let's ship it!** 🎉
