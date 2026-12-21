<!-- agents-kit: project brain v1 -->
# PROJECT.md - Single Source of Truth

> **Status:** NEW
> **Last updated:** - (by -)
> Status values: `NEW` -> `ACTIVE` -> `MAINTENANCE` -> `ARCHIVED`

**How this file works**
- **You (human):** write anything you know in **Section 0**. Rough and messy is fine: ideas, goals, links, references, deadlines, "I want it to feel like X".
- **Agent:** on first run, structures Section 0 into Sections 1-3, sets Status to `ACTIVE`, and from then on keeps Sections 4-6 current as the work happens. The agent never deletes Section 0.
- You can edit any section at any time. If you change scope here, the agent follows this file.

---

## 0. Raw brief (human writes here)
<!--
Dump everything. Example prompts to yourself:
- What are we building and for whom?
- Why does it matter? What should it feel like?
- Must-have features? Things to avoid?
- Tech preferences / existing code / deadline / budget?
- Links, references, competitors, screenshots (describe them).
-->

### THE MESSY VISION

**What we're building:**
An AI SaaS platform for automatic lead generation, follow-up, and customer engagement. This replaces 4-5 manual workers with full automation.

**The Problem:**
Currently, businesses use web scrapers for lead gen, manually call leads, and take follow-ups. This requires 4-5 people and is expensive, time-consuming, and tedious.

**Our Solution:**
A business owner comes to our platform, tells us about their business (customers, what they sell, what kind of leads they need). We store all this data, then automatically:
- Generate leads via intelligent web scraping
- Call and follow up via AI voice agents
- Send emails and WhatsApp messages via chatbots
- Manage everything in a CRM dashboard

**Selling Points:**
- No headache of managing it all
- Low costs (replace 4-5 people)
- Low time investment
- Fully automated

**The Flow:**
1. Business explains their business and needs (how many leads, etc.)
2. Our engine stores data in database, LLM arranges and structures it
3. We create a web scraping plan to get lead contact details
4. We create an outreach plan (who to contact when, how - WhatsApp, email, calls)
5. Everything managed in CRM

**Target Users:**
- Small business owners (solo entrepreneurs)
- Sales managers at companies
- Marketing agencies managing multiple clients
- Mixed user base - flexibility needed

**Phase 2 (Future):**
Add marketing campaign capabilities for businesses

**Current Focus:**
STEP 1 - Business Onboarding & Information Enrichment (LOCKED IN ✅)
STEP 2 - Lead Generation Engine & CRM (LOCKED IN ✅)

---

### STEP 1 DETAILED REQUIREMENTS (FINALIZED)

**What happens:**
1. Business/person logs in and enters details after account creation:
   - Business name and information
   - Website (if they have one)
   - Documents, PDFs, links
   - Manual text - whatever detail they can provide
   - Goal: Get as much info as possible upfront

2. With this info, we do web search and scraping:
   - Scrape their company website
   - Search Google for company info
   - Check social media (LinkedIn, Twitter, Facebook)
   - Look for news, reviews, directories
   - Get as much info from internet as possible

3. After enrichment, if anything is pending:
   - LLM decides what additional info is needed (it knows we'll be doing web scraping, so it knows what's required)
   - Ask follow-up questions if needed
   - Maximum 1 follow-up round (don't bore the user)
   - Mandatory fields marked as required

4. Store everything properly in database as structured data

**Form Structure:**
- **Standard fields (shown by default):**
  - Business name
  - Website URL
  - Industry
  - Target customer description
  - What they sell/offer
  
- **Optional fields (with note: "More info = better results"):**
  - Additional context
  - Documents/PDFs upload
  - Links to resources
  - Revenue size
  - Current lead gen methods
  - Pain points and goals

**Follow-up Logic:**
- Only happens if needed (if we have enough data, skip it)
- LLM autonomously decides what to ask based on gaps
- Smart dynamic form (reveals new fields based on initial answers)
- Maximum 1 follow-up round strictly enforced
- Mandatory fields marked as required

**During Enrichment:**
- User sees dashboard with free exploration
- Small progress indicator in corner ("Analyzing your business... 2-3 mins remaining")
- No forced tutorial or waiting screen
- Onboarding tour skipped - let them naturally explore

**Data Processing:**
- Document processing: Text extraction from PDFs/docs + store raw
- Web scraping: Full web search approach
- LLM extracts structured data into queryable fields
- Auto-approve if confidence high, otherwise request user review

**Structured Data Schema:**
```
Core Business Profile:
- company_name, industry, sub_industry
- company_size (employees/revenue tier)
- geographic_focus (countries/regions)
- website_url, linkedin_url, other_social_urls

Products/Services:
- primary_offerings[] (list)
- value_proposition (text)
- pricing_model (B2B/B2C, subscription/one-time, price range)

Target Customer:
- customer_type (B2B/B2C/both)
- target_industries[] (if B2B)
- target_demographics{} (if B2C: age, income, interests)
- customer_pain_points[]

Lead Gen Context:
- current_lead_sources[]
- ideal_lead_profile (description)
- monthly_lead_target (number)

Additional:
- competitors[]
- unique_selling_points[]
- tone_of_voice (formal/casual/technical)
```

**Error Handling:**
- Web scraping failures: Retry with backoff, then notify user to manually provide data
- Partial data: Proceed with what's available, mark fields as "unverified"

**Multi-Tenancy:**
- Agency/Multi-business model
- One user can own/access multiple workspaces (businesses)
- Role-based access: owner, admin, viewer per workspace
- Allows agencies to manage multiple clients
- Allows "done-for-you" service model

**Tech Preferences:**
- LLM: Cost-optimized mix (GPT-4o for critical tasks, GPT-4o-mini for simple extractions)
- LLM architecture: Swappable provider design
- Web scraping: Prefer custom-built for cost/quality, fallback to third-party if needed
- Database: Structured extraction into queryable fields
- Stack: Open to recommendations based on requirements

**Success Criteria for Step 1:**
- User can complete onboarding form
- System enriches data from multiple web sources
- LLM extracts accurate structured data
- Optional follow-up works (max 1 round)
- Data stored properly and ready for next step (lead generation planning)
- Production-ready quality with error handling

**Quality Bar:**
- Production-ready (not quick MVP)
- Proper error handling
- Tested thoroughly
- Timeline: Not rushed, focus on doing it right


---

## 1. What we're building
- **Name:** TBD
- **One-liner:** TBD
- **Problem / why now:** TBD
- **Target users:** TBD
- **Success looks like (measurable):** TBD
- **Non-goals (NOT building):** TBD

## 2. Scope
### Must-have (MVP)
- [ ] TBD

### Should-have
- [ ] TBD

### Later / ideas
- TBD

## 3. Tech & environment
- **Stack:** 
  - Frontend: Next.js 15 + React 19 + TypeScript + Tailwind CSS + shadcn/ui
  - Backend: Python 3.12 + FastAPI + Uvicorn
  - Database: Supabase (Managed PostgreSQL)
  - Job Queue: Celery + Redis
  - Scraping: Playwright + BeautifulSoup4
  - LLM: OpenAI API (GPT-4o-mini primarily)
  - Real-time: Socket.io (WebSocket)
  
- **Hosting / infra:** 
  - Frontend: Vercel (Free tier)
  - Backend: DigitalOcean Bangalore Droplet ($12/month, 2 vCPU, 4GB RAM)
  - Database: Supabase (Free tier: 500MB, 50K users)
  - File Storage: Cloudflare R2 or local VPS storage
  - Total monthly cost: $12 for MVP
  
- **Key services / APIs:** 
  - Supabase (auth, database, real-time)
  - OpenAI API (GPT-4o-mini for LLM operations)
  - Redis (message broker + cache)
  - Playwright (browser automation)
  - Socket.io (real-time updates)
  
- **Repo layout (top level):**
  ```
  freedom-ai-leadgen/
  ├── frontend/           # Next.js app
  │   ├── src/
  │   │   ├── app/        # App Router pages
  │   │   ├── components/ # React components
  │   │   ├── lib/        # Utilities
  │   │   └── stores/     # Zustand stores
  │   ├── public/
  │   └── package.json
  ├── backend/            # FastAPI app
  │   ├── app/
  │   │   ├── api/        # API routes
  │   │   ├── models/     # Pydantic models
  │   │   ├── services/   # Business logic
  │   │   ├── scrapers/   # Web scrapers
  │   │   ├── tasks/      # Celery tasks
  │   │   └── main.py
  │   ├── tests/
  │   └── pyproject.toml
  ├── docker-compose.yml
  └── README.md
  ```
  
- **Commands:**
  - install: 
    - Frontend: `cd frontend && pnpm install`
    - Backend: `cd backend && poetry install`
  - dev: 
    - Frontend: `cd frontend && pnpm dev`
    - Backend: `cd backend && poetry run uvicorn app.main:app --reload`
    - Worker: `cd backend && poetry run celery -A app.celery_app worker --loglevel=info`
    - Redis: `docker-compose up -d`
  - test: 
    - Frontend: `cd frontend && pnpm test`
    - Backend: `cd backend && poetry run pytest`
  - lint: 
    - Frontend: `cd frontend && pnpm lint`
    - Backend: `cd backend && poetry run ruff . && poetry run black --check .`
  - build: 
    - Frontend: `cd frontend && pnpm build`
    - Backend: `docker build -t lead-gen-api ./backend`
  - deploy: 
    - Frontend: `cd frontend && vercel --prod`
    - Backend: SSH to DigitalOcean, `git pull && docker-compose up -d --build`
    
- **Env vars needed (names only, never values):**
  - Backend:
    - SUPABASE_URL, SUPABASE_KEY
    - REDIS_URL
    - OPENAI_API_KEY
    - JWT_SECRET_KEY, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
    - CORS_ORIGINS
    - CLOUDFLARE_R2_ACCESS_KEY, CLOUDFLARE_R2_SECRET_KEY (optional)
  - Frontend:
    - NEXT_PUBLIC_API_URL
    - NEXT_PUBLIC_WS_URL
    - NEXT_PUBLIC_SUPABASE_URL
    - NEXT_PUBLIC_SUPABASE_ANON_KEY
    
- **Constraints (budget, deadline, compliance, devices/browsers, performance):**
  - Budget: $12/month for infrastructure (MVP)
  - Cost per trial customer: <$1.00 (OpenAI + proxies + validation)
  - Performance: <5 mins for business enrichment, <30 mins for 100 leads
  - Browser support: Modern browsers (Chrome, Firefox, Safari, Edge - last 2 versions)
  - Mobile: Responsive web only (no native apps for MVP)
  - Compliance: Indian market focus, web scraping legal review needed
  
- **Assumptions the agent made (confirm or correct):**
  - Monorepo structure (frontend + backend in same repo)
  - Python backend (best for AI/scraping work)
  - Supabase for managed database (saves time on auth/backups)
  - Vercel for frontend hosting (free tier, zero config)
  - DigitalOcean Bangalore for Indian IP (better for local scraping)
  - Cost-optimized approach (custom scrapers over expensive APIs)
  - Production-ready quality from day 1 (no MVP shortcuts)

---

## 4. Current status  *(agent-maintained)*
- **Phase:** not started
- **Working on now:** -
- **Done recently:** -
- **Blocked / waiting on:** -
- **Open questions:** -
- **Top risks:** -

## 5. Next actions  *(agent-maintained; first item = do next)*
1. Run project onboarding (agent reads Section 0 and fills this file).

## 6. Pointers  *(agent-maintained)*
- Tasks: `.agents/tracking/TASKS.md`
- Roadmap: `.agents/tracking/roadmap.md`
- Decisions: `.agents/memory/decisions.md` (latest: -)
- Architecture: `.agents/design/architecture.md`
- Known bugs: `.agents/tracking/bugs.md`
- Mistakes to avoid: `.agents/mistakes/MISTAKES.md`
- Progress log: `.agents/tracking/progress-log.md`


---

### STEP 2 DETAILED REQUIREMENTS (FINALIZED)

**What happens:**
After business onboarding is complete, the system automatically generates high-quality leads and stores them in CRM.

**Core Flow:**
1. **LLM Strategy Generation:**
   - Analyzes business profile from Step 1
   - Determines what kind of leads are needed
   - Creates custom search strategies for Indian data sources
   - Defines lead schema (required fields depend on business type)
   - Sets quality validation rules and scoring criteria

2. **User Settings Popup:**
   - Shows generated strategy in friendly UI
   - User configures: lead quantity (50/100/200), scheduling (now/daily/weekly), filters
   - User approves and clicks "Start Generating Leads"
   - Can modify settings mid-flight if needed

3. **Parallel Lead Scraping:**
   - Scrapes multiple Indian sources simultaneously:
     - Google Maps (local businesses)
     - JustDial (Indian SMB directory)
     - IndiaMART (B2B marketplace)
     - LinkedIn (professionals - careful, rate limited)
     - Facebook/Instagram business pages
     - TradeIndia, Sulekha, etc.
   - Each scraper runs independently, can fail gracefully
   - Real-time progress updates via WebSocket

4. **Lead Validation & Scoring:**
   - Validates emails (format, not disposable, prefer business domain)
   - Validates phones (10-digit Indian mobile, starts with 6-9)
   - Checks website accessibility
   - Calculates quality score (0-100):
     - Data completeness: 25%
     - Target match: 35%
     - Reachability: 25%
     - Recency: 15%
   - Filters out low-quality leads (<40 score)
   - Deduplicates within batch and against existing CRM

5. **Store in CRM:**
   - Organized by generation batch
   - Pipeline stages: New → Contacted → Qualified → Converted → Lost
   - Support for custom fields (dynamic schema per business)
   - Full-text search, filtering, tagging
   - Export to CSV

**Data Sources (Indian Market Focus):**
- **Tier 1 (Always scrape):**
  - Google Maps/Business
  - LinkedIn Company Pages
  - Google Search Results
  
- **Tier 2 (Best effort):**
  - JustDial, IndiaMART
  - Facebook, Instagram business
  - Review sites (Google, Trustpilot)
  - News & articles
  
- **Tier 3 (Nice-to-have):**
  - MCA (Ministry of Corporate Affairs)
  - GST database
  - Crunchbase, AngelList
  - Industry-specific directories

**Lead Schema (Dynamic per Business):**
LLM decides what fields to collect based on business needs.

Example for E-commerce agency:
- Required: company_name, contact_person, phone, email
- Optional: website, social_urls, company_size, revenue_estimate
- Computed: lead_score, lead_tier (hot/warm/cold), data_completeness

**Quality Control (The Game):**
- Multi-level validation (format, business rules, accessibility)
- Quality scoring with configurable thresholds
- Show user: "Generated 105 leads, 87 qualified, avg score 72"
- User can review flagged leads, approve/reject
- System learns from user corrections (future enhancement)

**Cost Constraints:**
- **Trial customers:** $0.50-1.00 budget per generation
- **Strategy:**
  - Custom scrapers (not third-party APIs) for cost control
  - Indian VPS ($6/mo shared across customers) = $0.06 per customer
  - GPT-4o-mini for LLM calls = $0.03 per customer
  - Residential proxies (if needed) = $0.20 per customer
  - Email validation = $0.15 per customer
  - Buffer for overages = $0.46
  - Total: ~$1.00 per trial customer

**CRM Features:**
- List view with filters (pipeline stage, lead score, batch, search)
- Detail view with full lead info and edit capability
- Quick actions: Email, Call, WhatsApp (for Step 3)
- Bulk operations: Tag, Assign, Export
- Multi-user workspace support (assign leads to team members)
- Activity tracking (notes, contact history)

**Background Jobs:**
- Job queue (Redis + Bull or Celery)
- Worker processes for scraping
- Real-time progress updates (WebSocket)
- Error recovery (retry, fallback sources, partial results)
- Monitoring (success rate, duration, cost per lead)

**User Experience:**
- Settings popup: Clear, intuitive, shows what system will do
- Progress bar: "Scraped 65/105 leads from Google Maps... 8 mins remaining"
- Notifications: "Lead generation complete! 87 new leads in CRM"
- CRM: Fast, searchable, mobile-responsive

**Scraper Architecture:**
- Individual modules per source (maintainability)
- Base class with common functionality (rate limiting, proxy rotation)
- Playwright for JS-heavy sites (Google Maps)
- BeautifulSoup for static sites (JustDial)
- Anti-bot strategies: slow scrolling, human-like delays, proxy rotation
- Graceful degradation: if one source fails, continue with others

**Success Metrics:**
- Lead quality score: >75% scored 60+ (qualified)
- Generation time: <30 mins for 100 leads
- Accuracy: >90% valid contact info
- Cost per lead: <$0.01 for trials
- User satisfaction: >80% say leads match target
- Trial conversion: >20% convert to paid (proves value)

**Key Decisions:**
- LLM decides everything (search strategy, lead schema, quality rules)
- Quality over quantity (100 good leads > 1000 bad ones)
- Indian market first (optimize for local data sources)
- Custom scrapers for cost control (build vs. buy)
- Dynamic lead schema (not one-size-fits-all)
- Real-time feedback (progress updates, not "wait 30 mins")
- Multi-workspace support (agencies managing multiple clients)

**Tech Stack (To be finalized):**
- Database: PostgreSQL or Supabase
- Job Queue: Redis + Bull (Node) or Celery (Python)
- Scrapers: Playwright + BeautifulSoup
- LLM: GPT-4o-mini (cost-optimized)
- Real-time: WebSocket (Socket.io or Django Channels)
- Hosting: Indian VPS (DigitalOcean Bangalore)

**Production Readiness:**
- All features included in MVP (no "Phase 2" shortcuts)
- Proper error handling and recovery
- Monitoring and alerts
- Cost tracking per job
- Budget enforcement
- Testing: unit, integration, real-world manual tests
- Security: input validation, rate limiting, auth

**What's NOT in Step 2:**
- Outreach automation (email, calls, WhatsApp) - That's Step 3
- Marketing campaigns - Phase 2
- Advanced analytics - Later
- Integrations (Salesforce, HubSpot) - Later
- Mobile apps - Web-responsive only for now