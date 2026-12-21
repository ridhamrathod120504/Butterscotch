# Implementation Roadmap: AI Lead Gen SaaS Platform

**Version:** 1.0  
**Last Updated:** 2026-12-13  
**Status:** READY TO BUILD  

---

## 🎯 Vision

Replace 4-5 manual workers with an AI-powered lead generation and outreach automation platform. Target market: Indian businesses (small to large).

**Selling Points:**
- No headache of managing it all
- Low costs (replace human team)
- Minimal time investment
- Fully automated

---

## 📋 What We've Finalized

### ✅ Step 1: Business Onboarding & Enrichment (LOCKED)

**Goal:** Capture comprehensive business information and enrich it automatically.

**Flow:**
1. User fills onboarding form (business name, website, industry, target customer, offerings + optional fields)
2. System scrapes web (company website, social media, news, directories)
3. LLM extracts structured data into queryable fields
4. If gaps exist, one follow-up round (max) with smart dynamic form
5. Data stored and ready for lead generation

**Key Files:**
- PRD: `.agents/design/onboarding-prd.md` (complete specification)
- Raw notes: `PROJECT.md` Section 0 + Step 1

**Success Criteria:**
- >85% complete onboarding
- >90% data extraction accuracy
- <5 mins enrichment time
- Production-ready quality

---

### ✅ Step 2: Lead Generation Engine & CRM (LOCKED)

**Goal:** Automatically generate high-quality leads and organize them in CRM.

**Flow:**
1. LLM analyzes business profile and creates custom lead gen strategy
2. User reviews settings popup (quantity, schedule, filters) and approves
3. System scrapes multiple Indian sources in parallel (Google Maps, JustDial, IndiaMART, LinkedIn, etc.)
4. Validates and scores leads (0-100 quality score)
5. Deduplicates and stores in CRM
6. User views/manages leads in dashboard

**Key Files:**
- PRD: `.agents/design/lead-generation-prd.md` (complete specification)
- Raw notes: `PROJECT.md` Step 2

**Success Criteria:**
- >75% leads scored 60+ (qualified)
- <30 mins to generate 100 leads
- >90% valid contact info
- <$0.01 cost per lead for trials
- >80% user satisfaction ("leads match my target")

**Cost Budget:** $0.50-1.00 per trial customer

---

### ⏳ Step 3: Multi-Channel Outreach (NEXT - Not Finalized Yet)

**Goal:** AI-powered outreach via voice calls, emails, WhatsApp.

**What we need to plan:**
- AI voice agent for calling leads
- Email automation with personalization
- WhatsApp chatbot integration
- Follow-up scheduling and tracking
- Response handling and pipeline updates

**Not documented yet - we'll tackle this next**

---

## 🏗️ Technical Architecture (High-Level)

### System Components

```
┌─────────────────────────────────────────────────────────┐
│                     Frontend (Web App)                   │
│  - React/Next.js (to be decided)                        │
│  - Responsive UI for onboarding, CRM, settings          │
│  - WebSocket for real-time updates                      │
└────────────────────┬────────────────────────────────────┘
                     │
                     ↓
┌─────────────────────────────────────────────────────────┐
│                   API Layer (Backend)                    │
│  - Node.js/Express or Python/FastAPI (to be decided)   │
│  - REST API + WebSocket server                          │
│  - Authentication & Authorization (JWT)                 │
│  - Rate limiting, input validation                      │
└────────────────────┬────────────────────────────────────┘
                     │
      ┌──────────────┼──────────────┐
      ↓              ↓               ↓
┌──────────┐  ┌──────────┐  ┌──────────────┐
│ Database │  │ Job Queue│  │ LLM Service  │
│ (Postgres│  │ (Redis + │  │ (OpenAI API) │
│  or      │  │  Bull/   │  │              │
│ Supabase)│  │  Celery) │  │ GPT-4o-mini  │
└────┬─────┘  └────┬─────┘  └──────────────┘
     │             │
     │             ↓
     │      ┌──────────────┐
     │      │ Scraper      │
     │      │ Workers      │
     │      │              │
     │      │ - Google Maps│
     │      │ - JustDial   │
     │      │ - IndiaMART  │
     │      │ - LinkedIn   │
     │      │ - etc.       │
     │      └──────────────┘
     │
     ↓
┌─────────────────┐
│ File Storage    │
│ (S3/GCS/R2)     │
│ - Uploaded docs │
│ - Scraped data  │
└─────────────────┘
```

### Data Sources (Indian Market)

**Tier 1 (Critical):**
- Google Maps/Business
- JustDial
- IndiaMART
- LinkedIn

**Tier 2 (Important):**
- Facebook, Instagram business pages
- TradeIndia, Sulekha
- Google Search results
- Review sites (Trustpilot, etc.)

**Tier 3 (Nice-to-have):**
- MCA database
- GST database
- Crunchbase, AngelList
- Industry directories

---

## 💰 Cost Management

### Trial Customer Budget: $0.50-1.00

**Cost Breakdown:**
```
VPS (Indian server, shared):     $0.06
LLM calls (GPT-4o-mini):         $0.03
Proxies (if needed):             $0.20
CAPTCHA solving (if needed):     $0.10
Email validation:                $0.15
Buffer for overages:             $0.46
───────────────────────────────────────
TOTAL:                           $1.00
```

### Optimization Strategies:
1. Use custom scrapers (not third-party APIs)
2. Share Indian VPS across all customers
3. Use GPT-4o-mini instead of GPT-4o (16x cheaper)
4. Slow rate limiting (avoid paid proxies when possible)
5. Cache aggressively (store scraped data 7-30 days)
6. Free tier quotas where available

### Revenue Model (To Be Decided):
- Free trial: 100 leads free
- Then: $50/month unlimited OR $0.01/lead pay-as-you-go
- Or tiered: $50 (500 leads), $100 (1500 leads), $200 (unlimited)

---

## 🛠️ Tech Stack (FINALIZED ✅)

### Frontend:
- [x] **Next.js 15** (React 19, App Router)
  - **Why:** Modern, fast, great DX, API routes built-in
  - Server components for performance
  - Easy deployment (Vercel free tier for MVP)
  - TypeScript for type safety

**Key Libraries:**
- **UI:** Tailwind CSS + shadcn/ui (beautiful components)
- **Forms:** React Hook Form + Zod validation
- **State:** Zustand (simpler than Redux)
- **API Client:** TanStack Query (React Query) for data fetching
- **WebSocket:** Socket.io-client for real-time updates
- **Charts:** Recharts for analytics

### Backend:
- [x] **Python 3.12 + FastAPI**
  - **Why:** Best for AI/ML, scraping, LLM integration
  - Fast async support (crucial for scrapers)
  - Auto-generated OpenAPI docs
  - Type hints with Pydantic
  - Easy to deploy

**Key Libraries:**
- **API Framework:** FastAPI + Uvicorn (ASGI server)
- **Async:** asyncio + aiohttp for concurrent scraping
- **Scraping:** Playwright (JS-heavy sites) + BeautifulSoup (static HTML)
- **LLM:** OpenAI Python SDK (GPT-4o-mini)
- **Validation:** Pydantic v2 (data models)
- **Auth:** python-jose (JWT tokens) + passlib (password hashing)
- **WebSocket:** python-socketio for real-time updates

### Database:
- [x] **Supabase (Managed PostgreSQL)**
  - **Why:** Saves massive time on auth, real-time, backups
  - Free tier: 500MB database, 50K monthly active users
  - Built-in auth (email/password, OAuth)
  - Real-time subscriptions (for live updates)
  - Automatic backups
  - Row-level security (RLS)
  - PostgREST API (bonus: instant REST API)

**Later upgrade path:** Self-host PostgreSQL if Supabase limits hit

### Job Queue:
- [x] **Celery + Redis**
  - **Why:** Industry standard for Python async tasks
  - Perfect for scraping jobs (long-running, retries)
  - Redis as message broker (also used for caching)
  - Flower for monitoring (web UI for Celery)
  - Easy to scale (add more workers)

**Alternative considered:** Dramatiq (simpler but less mature)

### Caching:
- [x] **Redis**
  - **Why:** Already needed for Celery, multi-use
  - Cache scraped HTML (7-30 days)
  - Cache LLM responses (save costs)
  - Session storage
  - Rate limiting counters

### File Storage:
- [x] **Cloudflare R2**
  - **Why:** Cheapest, S3-compatible, no egress fees
  - $0.015/GB/month storage (10x cheaper than S3)
  - Zero egress fees (huge saving)
  - S3-compatible API (easy migration if needed)
  - **Fallback:** Local storage on VPS for MVP (simplest)

### Hosting:
- [x] **Hybrid Approach (Cost-Optimized)**
  
  **Frontend:** Vercel (Free tier)
  - Zero config deployment
  - Global CDN
  - Automatic HTTPS
  - Preview deployments
  - Free for hobby projects
  
  **Backend + Workers:** DigitalOcean Bangalore Droplet ($12/month)
  - 2 vCPU, 4GB RAM, 80GB SSD
  - Indian IP (better for scraping local sites)
  - Run: FastAPI + Celery workers + Redis
  - Use Docker Compose for easy setup
  
  **Database:** Supabase (Free tier)
  
  **Total Monthly Cost (MVP):** $12/month

**Later upgrade path:**
- When traffic grows: Move to dedicated servers
- Backend: $24/month droplet (4GB → 8GB RAM)
- Workers: Separate $12/month droplet for Celery workers
- Or switch to Render/Railway for managed scaling

### Scraping Infrastructure:
- [x] **Playwright + Chromium**
  - **Why:** Handles JavaScript-heavy sites (Google Maps)
  - Browser automation
  - Anti-detection features
  - Can run headless on VPS
  
- [x] **BeautifulSoup4 + lxml**
  - **Why:** Fast for static HTML (JustDial, IndiaMART)
  - Lightweight, battle-tested
  
- [x] **httpx**
  - **Why:** Modern async HTTP client
  - Better than requests for async work
  
- [x] **Free Proxy Rotation (MVP)**
  - Use free proxy lists (accept failures)
  - Rotate user agents
  - Slow rate limiting (3-5 sec between requests)
  - **Upgrade later:** Bright Data/Oxylabs when paid customers

### LLM Integration:
- [x] **OpenAI API (GPT-4o-mini primarily)**
  - **Why:** Cheapest capable model
  - Structured output mode (JSON)
  - Function calling
  - $0.15/1M input tokens (vs $2.50 for GPT-4o)
  
- [x] **Fallback:** GPT-4o for critical tasks only
  - Use when GPT-4o-mini fails or low confidence
  - Business profile extraction (Step 1)
  - Complex lead strategy generation

### Real-Time Communication:
- [x] **Socket.io (Python + JavaScript)**
  - **Why:** Easy real-time updates
  - Works everywhere (WebSocket + fallbacks)
  - Room support (per-user channels)
  - Battle-tested

### DevOps & Monitoring:
- [x] **Docker + Docker Compose**
  - Containerize FastAPI, Celery workers, Redis
  - Easy deployment, consistent environments
  
- [x] **GitHub Actions** (CI/CD)
  - Auto-deploy on push to main
  - Run tests before deploy
  - Free for public repos
  
- [x] **Sentry** (Error tracking)
  - Free tier: 5K errors/month
  - Track frontend + backend errors
  
- [x] **Logs:** Python logging + file rotation
  - Store locally on VPS (MVP)
  - Later: Upgrade to Loki or ELK stack

### Development Tools:
- [x] **Package Management:**
  - Frontend: pnpm (faster than npm)
  - Backend: Poetry (better than pip)
  
- [x] **Code Quality:**
  - Frontend: ESLint + Prettier
  - Backend: Black (formatter) + Ruff (linter)
  - Pre-commit hooks
  
- [x] **Testing:**
  - Frontend: Vitest + React Testing Library
  - Backend: pytest + pytest-asyncio
  - E2E: Playwright Test
  
- [x] **API Documentation:**
  - FastAPI auto-generates Swagger UI
  - Postman collection for manual testing

### Security:
- [x] **Authentication:** Supabase Auth
  - Email/password, magic links
  - JWT tokens (httpOnly cookies)
  - Refresh token rotation
  
- [x] **API Security:**
  - Rate limiting (slowapi or Redis-based)
  - CORS configuration
  - Input validation (Pydantic)
  - SQL injection prevention (parameterized queries)
  - XSS prevention (React escapes by default)
  
- [x] **Secrets Management:**
  - `.env` files (never commit)
  - Environment variables on hosting
  - Rotate API keys regularly

---

## 📅 Development Phases

### Phase 1: Foundation (Weeks 1-2)

**Goal:** Basic project setup, database, auth

**Tasks:**
- [ ] Set up monorepo or separate frontend/backend repos
- [ ] Initialize frontend (Next.js/React)
- [ ] Initialize backend (FastAPI/Express)
- [ ] Set up PostgreSQL/Supabase
- [ ] Implement user authentication (signup, login, JWT)
- [ ] Create basic user dashboard (empty state)
- [ ] Deploy to staging environment

**Deliverable:** Users can sign up, log in, see empty dashboard

---

### Phase 2: Step 1 - Onboarding (Weeks 3-4)

**Goal:** Business onboarding form + web enrichment

**Tasks:**
- [ ] Build onboarding form UI (standard + optional fields)
- [ ] Implement document upload (PDF, DOC, links)
- [ ] Create business profile database schema
- [ ] Build web scraping service (website + social + news)
- [ ] Integrate LLM for data extraction (GPT-4o-mini)
- [ ] Implement follow-up logic (gap analysis + dynamic form)
- [ ] Store structured data in database
- [ ] Show enrichment progress to user
- [ ] Allow user to review/edit extracted data

**Deliverable:** User can onboard a business and get enriched profile

---

### Phase 3: Step 2A - Lead Gen Strategy (Week 5)

**Goal:** LLM generates lead generation strategy

**Tasks:**
- [ ] Design LLM prompt for strategy generation
- [ ] Implement strategy validation logic
- [ ] Build settings popup UI
- [ ] Create lead_generation_settings database table
- [ ] Allow user to configure and save settings

**Deliverable:** User sees generated strategy and can configure settings

---

### Phase 4: Step 2B - Scrapers (Weeks 6-8)

**Goal:** Build multi-source scraper system

**Tasks:**
- [ ] Set up scraper architecture (base class, individual modules)
- [ ] Implement Google Maps scraper (Playwright)
- [ ] Implement JustDial scraper
- [ ] Implement IndiaMART scraper
- [ ] Implement LinkedIn scraper (careful with rate limits)
- [ ] Add proxy rotation (if needed)
- [ ] Add rate limiting per source
- [ ] Test scrapers with real queries
- [ ] Handle errors gracefully (retries, fallbacks)

**Deliverable:** Each scraper can find 20-50 leads from its source

---

### Phase 5: Step 2C - Validation & CRM (Weeks 9-10)

**Goal:** Validate leads, score quality, store in CRM

**Tasks:**
- [ ] Implement lead validation pipeline (email, phone, website)
- [ ] Implement lead scoring algorithm
- [ ] Implement deduplication logic
- [ ] Create CRM database schema (leads, batches, tags, etc.)
- [ ] Build CRM list view UI (filters, search, sort)
- [ ] Build CRM detail view UI (edit, notes, actions)
- [ ] Implement export to CSV
- [ ] Add bulk operations (tag, assign, delete)

**Deliverable:** User can view, search, filter, and manage leads in CRM

---

### Phase 6: Step 2D - Job Queue & Background Processing (Week 11)

**Goal:** Async lead generation with real-time updates

**Tasks:**
- [ ] Set up job queue (Redis + Bull/Celery)
- [ ] Create worker processes for scraping
- [ ] Implement job status tracking
- [ ] Build WebSocket server for real-time updates
- [ ] Connect frontend to WebSocket
- [ ] Show progress bar during generation
- [ ] Handle job errors and retries
- [ ] Send notifications on completion

**Deliverable:** User clicks "Generate Leads", sees real-time progress, gets notified when done

---

### Phase 7: Testing & Polish (Week 12)

**Goal:** Test everything, fix bugs, polish UX

**Tasks:**
- [ ] Write unit tests (scrapers, validation, scoring)
- [ ] Write integration tests (end-to-end flow)
- [ ] Manual testing with 10 different business profiles
- [ ] Generate 1000 test leads, manually verify 100 (10% sample)
- [ ] Measure cost per lead (target: <$0.01)
- [ ] Optimize slow queries
- [ ] Fix critical bugs
- [ ] Polish UI/UX (loading states, error messages, empty states)
- [ ] Mobile responsive testing

**Deliverable:** Stable, tested, production-ready Steps 1 & 2

---

### Phase 8: Beta Launch (Week 13)

**Goal:** Launch to 10-20 beta users

**Tasks:**
- [ ] Deploy to production environment
- [ ] Set up monitoring (uptime, errors, costs)
- [ ] Set up logging (Sentry, LogRocket, etc.)
- [ ] Create onboarding guide for beta users
- [ ] Invite 10-20 beta users (friends, network)
- [ ] Collect feedback via surveys
- [ ] Monitor usage, track metrics
- [ ] Fix critical issues quickly

**Deliverable:** 20 beta users successfully onboarding and generating leads

---

### Phase 9: Step 3 - Outreach (Weeks 14-18)

**Goal:** Add AI voice calls, emails, WhatsApp automation

**THIS IS NOT PLANNED YET - We'll design this after Step 2 is validated**

---

### Phase 10: Public Launch (Week 19+)

**Goal:** Open to public, start marketing

**Tasks:**
- [ ] All beta feedback addressed
- [ ] Payment integration (Stripe)
- [ ] Pricing page and billing system
- [ ] Marketing website
- [ ] Legal docs (ToS, Privacy Policy)
- [ ] Customer support system (email, chat)
- [ ] Launch on Product Hunt, Hacker News, etc.
- [ ] Start paid ads (Google, Facebook)

**Deliverable:** Public launch, start acquiring paying customers

---

## 🎯 Success Metrics

### Technical Metrics:
- Uptime: >99.5%
- Onboarding completion: >85%
- Data extraction accuracy: >90%
- Lead generation time: <30 mins for 100 leads
- Lead quality (avg score): >70
- Valid contact info: >90%
- Cost per trial customer: <$1.00

### Business Metrics:
- Beta users: 20
- Beta conversion rate: >20% (proves value)
- Avg leads per customer: 100-200/month
- User satisfaction: >80% ("leads match my target")
- Churn rate: <10%/month

### Launch Goals (3 Months After Public Launch):
- 100 total users
- 30 paying customers
- $1500+ MRR (monthly recurring revenue)
- <5% error rate
- Positive unit economics (revenue > costs)

---

## 🚨 Risks & Mitigation

### Risk 1: Scrapers Get Blocked
**Likelihood:** High  
**Impact:** Critical (no leads = no value)  
**Mitigation:**
- Build multiple scrapers (if one fails, others continue)
- Use proxies and rate limiting
- Have fallback to third-party APIs
- Monitor scraper success rates, fix quickly when they break

### Risk 2: Poor Lead Quality
**Likelihood:** Medium  
**Impact:** High (bad leads = no conversions = churn)  
**Mitigation:**
- Aggressive quality filtering (score >60 only)
- Manual verification during beta (sample 10% of leads)
- Let users mark leads as "good/bad", learn from feedback
- Iterate on scoring algorithm

### Risk 3: Cost Overruns
**Likelihood:** Medium  
**Impact:** Medium (can't sustain $1+ per trial)  
**Mitigation:**
- Track costs per job in database
- Set hard budget limits (kill job if exceeds $1)
- Optimize: use cheaper LLM, minimize API calls, cache aggressively
- Consider cheaper/free data sources first

### Risk 4: Slow Lead Generation (>1 hour)
**Likelihood:** Medium  
**Impact:** Medium (bad UX, users abandon)  
**Mitigation:**
- Parallel scraping (all sources at once)
- Set 30-min timeout, proceed with partial results
- Optimize scraper speed (browser pooling, faster selectors)
- Show real-time progress so user knows it's working

### Risk 5: Legal Issues (Scraping)
**Likelihood:** Low (but unknown)  
**Impact:** High (could shut down)  
**Mitigation:**
- Research Indian laws on web scraping
- Respect robots.txt and rate limits
- Don't scrape personal data (focus on business info)
- Have clear ToS: users responsible for legal use
- Get legal review before public launch

### Risk 6: Competition
**Likelihood:** High (Clay, Apollo, ZoomInfo exist)  
**Impact:** Medium (harder to acquire customers)  
**Mitigation:**
- Focus on Indian market (less competition)
- Emphasize "fully automated" (not just data provider)
- Tight integration with outreach (Steps 3)
- Lower pricing than US-focused competitors

---

## 📚 Documentation Created

1. **PROJECT.md** - Single source of truth (raw vision + finalized requirements)
2. **.agents/design/onboarding-prd.md** - Complete spec for Step 1 (Business Onboarding)
3. **.agents/design/lead-generation-prd.md** - Complete spec for Step 2 (Lead Gen & CRM)
4. **This file (.agents/design/IMPLEMENTATION-ROADMAP.md)** - Overall roadmap and plan

---

## ✅ Next Steps

### Immediate (Today/Tomorrow):
1. ✅ Finalize tech stack decisions (see "Tech Stack Decisions Needed" section)
2. ✅ Set up development environment (repos, database, etc.)
3. ✅ Start Phase 1 tasks (project setup, auth)

### This Week:
4. Manual test: Scrape 50-100 leads yourself (validate data sources work)
5. Build first scraper (Google Maps) as proof of concept
6. Test LLM strategy generation with real business profiles

### This Month:
7. Complete Phases 1-3 (foundation + onboarding)
8. Get first full end-to-end flow working (1 business onboarded, profile enriched)
9. Start building scrapers (Phase 4)

### Next Month:
10. Complete Phases 4-6 (scrapers, validation, CRM, job queue)
11. Test with 5 real businesses (friends, beta testers)
12. Measure actual costs per customer

### In 3 Months:
13. Beta launch with 20 users
14. Collect feedback, iterate
15. Plan Step 3 (outreach automation)
16. Prepare for public launch

---

## 🤝 Need Help With?

### Technical Decisions:
- Confirm tech stack (see "Tech Stack Decisions Needed")
- Database schema review
- Scraping strategy (custom vs. third-party)

### Business Decisions:
- Pricing model ($50/month unlimited? $0.01/lead? Both?)
- Target customer (agencies? SMBs? Enterprise?)
- Marketing strategy (how to get first 100 customers?)

### Legal/Compliance:
- Web scraping legality in India
- Terms of Service / Privacy Policy
- GDPR (if targeting EU later)

---

**Ready to build!** 🚀

Let me know when you want to:
1. Finalize tech stack
2. Set up project structure
3. Start coding Phase 1

Or if you want to plan Step 3 (Outreach) next.
