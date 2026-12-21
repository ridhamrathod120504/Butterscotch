# Technical Design Document: MVP Implementation

**Feature:** MVP Implementation - AI-Powered Lead Generation SaaS  
**Version:** 1.0  
**Status:** Draft  
**Last Updated:** 2024-12-13

---

## Overview

This document specifies the technical design for a complete AI-powered lead generation SaaS platform. The system automates business onboarding, web enrichment, lead generation, and CRM management, replacing 4-5 manual workers with full automation.

**Core Value Proposition:**
- Business owner provides company details → System enriches data from web → AI generates custom lead strategy → Multi-source scraping finds 100+ leads → Stored in CRM with quality scores

**Key Components:**
1. **Frontend (Next.js):** Dashboard, onboarding forms, CRM interface
2. **Backend API (FastAPI):** REST endpoints, authentication, business logic
3. **Job Queue (Celery + Redis):** Background tasks for scraping and enrichment
4. **Database (Supabase PostgreSQL):** Structured data storage with RLS
5. **LLM Service (OpenAI):** Data extraction, strategy generation, follow-ups
6. **Scraper Modules:** Google Maps, JustDial, IndiaMART, LinkedIn

---

## Architecture

### System Diagram

```mermaid
graph TB
    User[User Browser] -->|HTTPS| NextJS[Next.js Frontend<br/>Vercel]
    NextJS -->|REST API| FastAPI[FastAPI Backend<br/>DigitalOcean VPS]
    NextJS -->|WebSocket| FastAPI
    
    FastAPI -->|Auth & Data| Supabase[(Supabase<br/>PostgreSQL)]
    FastAPI -->|Enqueue Jobs| Redis[(Redis<br/>Message Broker)]
    FastAPI -->|LLM Calls| OpenAI[OpenAI API<br/>GPT-4o-mini]
    
    Redis -->|Consume Tasks| Celery[Celery Workers<br/>4 concurrent]
    
    Celery -->|Scrape| GMaps[Google Maps]
    Celery -->|Scrape| JustDial[JustDial]
    Celery -->|Scrape| IndiaMART[IndiaMART]
    Celery -->|Scrape| LinkedIn[LinkedIn]
    
    Celery -->|Store Results| Supabase
    Celery -->|Progress Updates| Redis
    
    FastAPI -->|Poll Progress| Redis
    
    style NextJS fill:#0070f3
    style FastAPI fill:#009688
    style Supabase fill:#3ecf8e
    style Redis fill:#dc382d
    style Celery fill:#37814a
    style OpenAI fill:#10a37f
```

### Data Flow

**Phase 1: Business Onboarding**
```
User fills form → POST /api/v1/businesses
  ↓
Store in DB → Enqueue enrichment task
  ↓
Celery worker: Scrape website + Google + LinkedIn + social
  ↓
Aggregate content → LLM extraction → Structured data
  ↓
If quality_score < 75 → Generate follow-up questions
  ↓
User answers → Re-extract → Mark complete
```

**Phase 2: Lead Generation**
```
User clicks "Generate Leads" → POST /api/v1/leads/generate
  ↓
LLM creates strategy (search queries, schema, scoring rules)
  ↓
Show settings popup → User approves
  ↓
Enqueue scraping tasks (parallel: Maps + JustDial + IndiaMART + LinkedIn)
  ↓
Each scraper: Extract → Validate → Score → Deduplicate
  ↓
Store in leads table → Update progress via WebSocket
  ↓
Complete → Show results in CRM
```

---

## Components and Interfaces

### Frontend Components (Next.js)

**Directory Structure:**
```
frontend/src/
├── app/
│   ├── (auth)/
│   │   ├── login/page.tsx
│   │   └── signup/page.tsx
│   ├── (dashboard)/
│   │   ├── layout.tsx                # Dashboard shell with sidebar
│   │   ├── page.tsx                  # Dashboard home
│   │   ├── businesses/
│   │   │   ├── page.tsx              # Business list
│   │   │   ├── [id]/page.tsx         # Business detail
│   │   │   └── new/page.tsx          # Onboarding form
│   │   ├── leads/
│   │   │   ├── page.tsx              # Lead list (CRM)
│   │   │   └── [id]/page.tsx         # Lead detail
│   │   └── settings/page.tsx
│   └── api/                           # Next.js API routes (proxies)
│
├── components/
│   ├── ui/                            # shadcn/ui primitives
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── dialog.tsx
│   │   ├── table.tsx
│   │   └── ...
│   ├── dashboard/
│   │   ├── Sidebar.tsx
│   │   ├── Header.tsx
│   │   └── StatsCard.tsx
│   ├── businesses/
│   │   ├── OnboardingForm.tsx        # Multi-step form
│   │   ├── EnrichmentProgress.tsx    # Real-time progress
│   │   ├── FollowUpForm.tsx          # Dynamic follow-up
│   │   └── BusinessCard.tsx
│   ├── leads/
│   │   ├── LeadsList.tsx             # Data table with filters
│   │   ├── LeadCard.tsx
│   │   ├── LeadDetail.tsx
│   │   ├── GenerateLeadsButton.tsx
│   │   ├── LeadGenSettings.tsx       # Strategy config popup
│   │   └── LeadGenProgress.tsx       # Real-time progress
│   └── shared/
│       ├── FileUpload.tsx
│       └── RichTextEditor.tsx
│
├── lib/
│   ├── api.ts                         # API client wrapper
│   ├── websocket.ts                   # Socket.io client
│   └── utils.ts
│
└── stores/
    ├── authStore.ts                   # Zustand: user, token
    ├── businessStore.ts               # Current business context
    └── leadStore.ts                   # Lead filters, selections
```

**Key Pages:**

1. **Onboarding Form (`businesses/new/page.tsx`)**
   - Multi-step wizard: Basic Info → Details → Documents → Review
   - Auto-save every 30 seconds (localStorage + API)
   - File upload (PDF/DOC/DOCX, max 10MB, up to 5 files)
   - Character counters on text areas
   - Submit → Redirect to dashboard with progress indicator

2. **Dashboard (`(dashboard)/page.tsx`)**
   - Stats cards: Total Leads, New Leads, Hot/Warm/Cold breakdown
   - Recent lead generation batches (table)
   - Business profile completion status
   - Enrichment progress indicator (if running)
   - Quick action: "Generate Leads" button

3. **CRM Lead List (`leads/page.tsx`)**
   - Data table: 50 leads per page
   - Columns: Company, Contact, Industry, Phone, Email, Score, Tier, Stage
   - Filters: Pipeline stage, tier, batch, date range
   - Full-text search (debounced, 300ms)
   - Sortable columns
   - Bulk actions: Select → Change stage, Export CSV
   - Click row → Open detail modal

4. **Lead Detail Modal (`leads/[id]/page.tsx`)**
   - Full lead info: Contact, company, validation status
   - Score breakdown visualization
   - Notes textarea (save on blur)
   - Contact history timeline
   - Quick actions: Email, Call, WhatsApp (placeholders)
   - Edit mode toggle

5. **Lead Gen Settings Dialog (`LeadGenSettings.tsx`)**
   - Generated strategy display (read-only, friendly format)
   - User controls:
     - Target count: Radio buttons (50, 100, 200)
     - Schedule: Dropdown (Now, Daily, Weekly) + time picker
     - Geographic filters: Multi-select
     - Industry filters: Inclusions/exclusions
     - Minimum score: Slider (40-100)
     - Required fields: Checkboxes (email, phone, LinkedIn)
   - Cost estimate: "~$0.85 for 100 leads"
   - Start button → Enqueue job → Close dialog → Show progress

---

### Backend Services (FastAPI)

**Directory Structure:**
```
backend/app/
├── main.py                            # FastAPI app + CORS + routers
├── config.py                          # Pydantic settings from env
├── dependencies.py                    # Auth, DB injection
│
├── api/
│   └── v1/
│       ├── auth.py                    # POST /login, /signup, /logout
│       ├── businesses.py              # CRUD /businesses
│       ├── leads.py                   # CRUD /leads, /generate
│       ├── jobs.py                    # GET /jobs/:id/status
│       └── workspaces.py              # Workspace management
│
├── models/                            # SQLAlchemy models (if needed)
│   ├── __init__.py
│   └── ...
│
├── schemas/                           # Pydantic request/response models
│   ├── auth.py                        # LoginRequest, TokenResponse
│   ├── business.py                    # BusinessCreate, BusinessResponse
│   ├── lead.py                        # LeadCreate, LeadResponse
│   └── job.py                         # JobStatus, JobProgress
│
├── services/
│   ├── auth_service.py                # JWT generation, validation
│   ├── business_service.py            # Business CRUD logic
│   ├── enrichment_service.py          # Orchestrate enrichment
│   ├── lead_service.py                # Lead CRUD, generation logic
│   ├── llm_service.py                 # OpenAI API wrapper
│   ├── validation_service.py          # Email, phone, website validation
│   └── scoring_service.py             # Lead quality scoring
│
├── scrapers/
│   ├── base_scraper.py                # Abstract base class
│   ├── google_maps_scraper.py
│   ├── justdial_scraper.py
│   ├── indiamart_scraper.py
│   └── linkedin_scraper.py
│
├── tasks/                             # Celery tasks
│   ├── enrichment_tasks.py            # enrich_business(business_id)
│   └── scraping_tasks.py              # scrape_leads(job_id, strategy)
│
├── db/
│   ├── supabase.py                    # Supabase client singleton
│   └── redis.py                       # Redis client singleton
│
└── utils/
    ├── fingerprint.py                 # Lead deduplication hash
    ├── document_parser.py             # PDF/DOC text extraction
    ├── logging.py                     # Structured logging
    └── rate_limiter.py                # Redis-based rate limiting
```

**Key Services:**

1. **LLM Service (`llm_service.py`)**
   ```python
   class LLMService:
       def extract_business_data(
           self, 
           raw_content: dict[str, str],  # {source: content}
           form_data: dict
       ) -> BusinessProfile:
           """Extract structured data from scraped content."""
           # Aggregate all content
           # Build prompt with schema
           # Call GPT-4o-mini with structured output
           # Return BusinessProfile with confidence scores
       
       def generate_follow_up_questions(
           self, 
           profile: BusinessProfile
       ) -> list[FollowUpQuestion]:
           """Generate dynamic follow-up form."""
           # Identify missing/low-confidence fields
           # Generate max 10 questions
           # Mark as mandatory/optional
       
       def generate_lead_strategy(
           self, 
           profile: BusinessProfile
       ) -> LeadGenStrategy:
           """Create custom lead gen strategy."""
           # Analyze target customer, offerings
           # Define search queries per source
           # Define lead schema (required fields)
           # Define scoring rules
           # Set minimum quality threshold
   ```

2. **Enrichment Service (`enrichment_service.py`)**
   ```python
   class EnrichmentService:
       def start_enrichment(self, business_id: str):
           """Enqueue enrichment task."""
           # Update status to 'enriching'
           # Enqueue Celery task
           # Return job_id
       
       def scrape_sources(self, business: Business) -> dict[str, str]:
           """Scrape all sources in parallel."""
           # Website scraping (if URL provided)
           # Google search + results scraping
           # LinkedIn company page
           # Twitter/Facebook/Instagram profiles
           # News articles
           # Return {source: content}
   ```

3. **Lead Service (`lead_service.py`)**
   ```python
   class LeadService:
       def generate_leads(
           self, 
           business_id: str,
           settings: LeadGenSettings
       ) -> str:  # job_id
           """Start lead generation job."""
           # Get business profile
           # Generate or use existing strategy
           # Enqueue scraping task
           # Return job_id
       
       def validate_lead(self, lead: RawLead) -> LeadValidation:
           """Validate lead data."""
           # Email: format + domain checks
           # Phone: 10-digit Indian mobile format
           # Website: HTTP HEAD request
           # Return validation results
       
       def score_lead(
           self, 
           lead: Lead,
           profile: BusinessProfile,
           rules: ScoringRules
       ) -> int:
           """Calculate quality score 0-100."""
           # Data completeness: 25%
           # Target match: 35%
           # Reachability: 25%
           # Recency: 15%
       
       def deduplicate_leads(
           self, 
           leads: list[Lead],
           business_id: str
       ) -> list[Lead]:
           """Remove duplicates within batch and against CRM."""
           # Generate fingerprint (MD5 of name + phone)
           # Check against existing
           # Return unique leads
   ```

4. **Scraper Base Class (`base_scraper.py`)**
   ```python
   class BaseScraper(ABC):
       def __init__(self, config: ScraperConfig):
           self.config = config
           self.rate_limiter = RateLimiter(max_requests=10, window=60)
           self.user_agents = UserAgentRotator()
       
       @abstractmethod
       async def search(self, query: SearchQuery) -> list[RawLead]:
           """Execute search and return raw leads."""
           pass
       
       async def retry_with_backoff(
           self, 
           func, 
           max_retries=3
       ):
           """Retry with exponential backoff."""
           # Delays: 5s, 15s, 45s
       
       def normalize_lead(self, raw: dict) -> RawLead:
           """Convert scraper-specific format to common format."""
           pass
   ```

---

## API Endpoints

### Authentication (`/api/v1/auth`)

| Method | Path | Auth | Request | Response | Purpose |
|--------|------|------|---------|----------|---------|
| POST | `/signup` | None | `{email, password, name}` | `{token, user}` | Create account |
| POST | `/login` | None | `{email, password}` | `{token, user}` | Authenticate |
| POST | `/logout` | JWT | None | `{success}` | Invalidate token |
| POST | `/refresh` | JWT | None | `{token}` | Refresh expired token |
| POST | `/forgot-password` | None | `{email}` | `{success}` | Send reset email |

### Workspaces (`/api/v1/workspaces`)

| Method | Path | Auth | Request | Response | Purpose |
|--------|------|------|---------|----------|---------|
| GET | `/` | JWT | None | `{workspaces[]}` | List user's workspaces |
| POST | `/` | JWT | `{name}` | `{workspace}` | Create workspace |
| GET | `/:id` | JWT | None | `{workspace}` | Get workspace details |
| POST | `/:id/invite` | JWT | `{email, role}` | `{invitation}` | Invite user |

### Businesses (`/api/v1/businesses`)

| Method | Path | Auth | Request | Response | Purpose |
|--------|------|------|---------|----------|---------|
| GET | `/` | JWT | `?workspace_id` | `{businesses[]}` | List businesses |
| POST | `/` | JWT | `BusinessCreate` | `{business, job_id}` | Create + start enrichment |
| GET | `/:id` | JWT | None | `{business}` | Get business details |
| PATCH | `/:id` | JWT | `BusinessUpdate` | `{business}` | Update business |
| DELETE | `/:id` | JWT | None | `{success}` | Delete business |
| GET | `/:id/follow-up` | JWT | None | `{questions[]}` | Get follow-up questions |
| POST | `/:id/follow-up` | JWT | `{answers{}}` | `{business}` | Submit follow-up answers |
| POST | `/:id/documents` | JWT | `multipart/form-data` | `{urls[]}` | Upload documents |

**BusinessCreate Schema:**
```json
{
  "workspace_id": "uuid",
  "company_name": "string (2-100 chars)",
  "industry": "string",
  "target_customer": "string (50-500 chars)",
  "offerings": "string (50-500 chars)",
  "website_url": "string (optional)",
  "company_size": "string (optional)",
  "geographic_focus": ["string"],
  "additional_context": "string (optional)",
  "document_urls": ["string (optional)"]
}
```

### Leads (`/api/v1/leads`)

| Method | Path | Auth | Request | Response | Purpose |
|--------|------|------|---------|----------|---------|
| GET | `/` | JWT | `?business_id&stage&tier&search&limit&offset` | `{leads[], total}` | List leads (CRM) |
| POST | `/generate` | JWT | `LeadGenRequest` | `{job_id, estimated_cost}` | Start lead generation |
| GET | `/:id` | JWT | None | `{lead}` | Get lead details |
| PATCH | `/:id` | JWT | `LeadUpdate` | `{lead}` | Update lead |
| DELETE | `/:id` | JWT | None | `{success}` | Delete lead |
| PATCH | `/bulk` | JWT | `{ids[], action, params}` | `{updated_count}` | Bulk operations |
| GET | `/export` | JWT | `?ids[]` | CSV file | Export leads to CSV |

**LeadGenRequest Schema:**
```json
{
  "business_id": "uuid",
  "settings": {
    "target_count": 100,
    "schedule_type": "manual",
    "schedule_time": "string (optional)",
    "geographic_filters": ["string"],
    "industry_inclusions": ["string"],
    "industry_exclusions": ["string"],
    "minimum_score": 60,
    "require_email": true,
    "require_phone": true,
    "require_linkedin": false
  }
}
```

### Jobs (`/api/v1/jobs`)

| Method | Path | Auth | Request | Response | Purpose |
|--------|------|------|---------|----------|---------|
| GET | `/:id/status` | JWT | None | `{status, progress, message}` | Poll job status |
| GET | `/:id/result` | JWT | None | `{result}` | Get job result |
| DELETE | `/:id` | JWT | None | `{success}` | Cancel job |

**Job Status Response:**
```json
{
  "job_id": "uuid",
  "status": "pending|in_progress|completed|failed",
  "progress": 65,
  "message": "Scraped 65/100 leads from Google Maps...",
  "started_at": "2024-12-13T10:00:00Z",
  "estimated_completion": "2024-12-13T10:08:00Z",
  "result": {
    "total_found": 105,
    "total_valid": 87,
    "total_stored": 85,
    "average_score": 72.4,
    "cost_usd": 0.87
  }
}
```

### WebSocket Events

**Client → Server:**
- `subscribe_job`: `{job_id}` - Subscribe to job updates
- `unsubscribe_job`: `{job_id}` - Unsubscribe

**Server → Client:**
- `job_progress`: `{job_id, progress, message, status}`
- `job_complete`: `{job_id, result}`
- `job_failed`: `{job_id, error}`

---

## Database Schema

### Core Tables

**workspaces**
```sql
CREATE TABLE workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(255) NOT NULL,
  owner_id UUID REFERENCES auth.users(id),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_workspaces_owner ON workspaces(owner_id);
```

**workspace_members**
```sql
CREATE TABLE workspace_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE,
  role VARCHAR(50) DEFAULT 'member', -- 'owner', 'admin', 'member', 'viewer'
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(workspace_id, user_id)
);

CREATE INDEX idx_members_workspace ON workspace_members(workspace_id);
CREATE INDEX idx_members_user ON workspace_members(user_id);
```

**businesses**
```sql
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
```

**leads**
```sql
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
CREATE INDEX idx_leads_batch ON leads(generation_batch_id);
```

**lead_generation_batches**
```sql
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
```

**lead_generation_settings**
```sql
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

### Row-Level Security (RLS)

```sql
-- Enable RLS
ALTER TABLE businesses ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_generation_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_generation_settings ENABLE ROW LEVEL SECURITY;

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

-- Similar policies for other tables...
```

---

## Key Algorithms

### 1. Lead Quality Scoring

**Algorithm:**
```python
def calculate_lead_score(
    lead: Lead,
    profile: BusinessProfile,
    rules: ScoringRules
) -> int:
    """
    Calculate lead quality score (0-100).
    
    Weights:
    - Data completeness: 25%
    - Target match: 35%
    - Reachability: 25%
    - Recency: 15%
    """
    
    # Data Completeness (25 points)
    required_fields = ['company_name', 'phone', 'email', 'industry']
    optional_fields = ['website', 'linkedin_url', 'contact_person', 'city']
    
    required_score = sum(
        1 for f in required_fields if getattr(lead, f)
    ) / len(required_fields)
    
    optional_score = sum(
        1 for f in optional_fields if getattr(lead, f)
    ) / len(optional_fields)
    
    completeness_score = (required_score * 0.7 + optional_score * 0.3) * 25
    
    # Target Match (35 points)
    industry_match = (
        lead.industry in profile.target_industries
    ) if profile.target_industries else 0.5
    
    location_match = (
        lead.city in profile.geographic_focus
    ) if profile.geographic_focus else 0.5
    
    size_match = (
        lead.company_size == profile.target_company_size
    ) if profile.target_company_size else 0.5
    
    target_score = (
        industry_match * 0.5 + 
        location_match * 0.3 + 
        size_match * 0.2
    ) * 35
    
    # Reachability (25 points)
    email_score = 10 if lead.email_valid else 0
    phone_score = 10 if lead.phone_valid else 0
    website_score = 5 if lead.website_active else 0
    
    reachability_score = email_score + phone_score + website_score
    
    # Recency (15 points)
    # Assumes scraped data is recent
    recency_score = 15
    
    # Total
    total_score = (
        completeness_score +
        target_score +
        reachability_score +
        recency_score
    )
    
    return int(min(100, max(0, total_score)))
```

### 2. Lead Deduplication

**Fingerprint Generation:**
```python
import hashlib
import re

def generate_fingerprint(lead: Lead) -> str:
    """
    Generate unique fingerprint for deduplication.
    Uses normalized company_name + phone.
    """
    # Normalize company name
    name = lead.company_name.lower()
    name = re.sub(r'[^a-z0-9]', '', name)  # Remove special chars
    name = re.sub(r'(pvt|ltd|llc|inc|corp)$', '', name)  # Remove suffixes
    
    # Normalize phone
    phone = re.sub(r'\D', '', lead.phone)  # Digits only
    phone = phone[-10:]  # Last 10 digits
    
    # Generate MD5 hash
    combined = f"{name}:{phone}"
    fingerprint = hashlib.md5(combined.encode()).hexdigest()
    
    return fingerprint

def deduplicate_leads(
    new_leads: list[Lead],
    business_id: str,
    db: Database
) -> list[Lead]:
    """
    Remove duplicates within batch and against existing CRM.
    """
    unique_leads = []
    seen_fingerprints = set()
    
    # Get existing fingerprints from DB
    existing = db.query(
        "SELECT fingerprint FROM leads WHERE business_id = $1",
        business_id
    )
    existing_fingerprints = {row['fingerprint'] for row in existing}
    
    for lead in new_leads:
        fingerprint = generate_fingerprint(lead)
        
        if fingerprint not in seen_fingerprints and \
           fingerprint not in existing_fingerprints:
            lead.fingerprint = fingerprint
            unique_leads.append(lead)
            seen_fingerprints.add(fingerprint)
    
    return unique_leads
```

### 3. Email Validation

```python
import re
import dns.resolver
from email_validator import validate_email, EmailNotValidError

DISPOSABLE_DOMAINS = {
    'tempmail.com', 'guerrillamail.com', '10minutemail.com',
    'mailinator.com', 'throwaway.email', # ... more
}

def validate_email_address(email: str) -> dict:
    """
    Validate email format, domain, and disposability.
    """
    result = {
        'valid': False,
        'format_valid': False,
        'domain_valid': False,
        'disposable': False,
        'business_domain': False
    }
    
    # Format validation
    try:
        validation = validate_email(email, check_deliverability=False)
        result['format_valid'] = True
        email = validation.normalized
    except EmailNotValidError:
        return result
    
    # Extract domain
    domain = email.split('@')[1]
    
    # Check disposable
    if domain in DISPOSABLE_DOMAINS:
        result['disposable'] = True
        return result
    
    # Check business domain (not Gmail/Yahoo/etc)
    public_domains = {
        'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
        'rediffmail.com', 'ymail.com'
    }
    result['business_domain'] = domain not in public_domains
    
    # DNS MX record check
    try:
        mx_records = dns.resolver.resolve(domain, 'MX')
        result['domain_valid'] = len(mx_records) > 0
    except:
        result['domain_valid'] = False
    
    result['valid'] = (
        result['format_valid'] and 
        result['domain_valid'] and 
        not result['disposable']
    )
    
    return result
```

### 4. Phone Validation

```python
import re

def validate_indian_phone(phone: str) -> dict:
    """
    Validate Indian phone number format.
    """
    result = {
        'valid': False,
        'formatted': None,
        'type': None  # 'mobile' or 'landline'
    }
    
    # Extract digits
    digits = re.sub(r'\D', '', phone)
    
    # Remove country code if present
    if digits.startswith('91'):
        digits = digits[2:]
    elif digits.startswith('+91'):
        digits = digits[3:]
    
    # Mobile: 10 digits starting with 6-9
    mobile_pattern = r'^[6-9]\d{9}$'
    if re.match(mobile_pattern, digits):
        result['valid'] = True
        result['type'] = 'mobile'
        result['formatted'] = f"+91 {digits[:5]} {digits[5:]}"
        return result
    
    # Landline: 2-4 digit area code + 6-8 digit number
    landline_pattern = r'^\d{10,12}$'
    if re.match(landline_pattern, digits):
        result['valid'] = True
        result['type'] = 'landline'
        result['formatted'] = f"+91 {digits}"
        return result
    
    return result
```

---

## Integration Points

### 1. Supabase Integration

**Authentication:**
```python
# Backend: Verify JWT from Supabase
from supabase import create_client

supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

def verify_token(token: str) -> dict:
    """Verify JWT and return user."""
    user = supabase.auth.get_user(token)
    return user
```

**Database Access:**
```python
# Direct SQL via Supabase client
response = supabase.table('businesses').select('*').eq('id', business_id).execute()

# Or use asyncpg for performance
import asyncpg

pool = await asyncpg.create_pool(settings.DATABASE_URL)
rows = await pool.fetch("SELECT * FROM businesses WHERE id = $1", business_id)
```

**Real-time Subscriptions (Optional):**
```typescript
// Frontend: Subscribe to lead updates
const channel = supabase
  .channel('leads-changes')
  .on(
    'postgres_changes',
    {
      event: 'INSERT',
      schema: 'public',
      table: 'leads',
      filter: `business_id=eq.${businessId}`
    },
    (payload) => {
      console.log('New lead:', payload.new)
      // Update UI
    }
  )
  .subscribe()
```

### 2. OpenAI Integration

**Service Wrapper:**
```python
from openai import AsyncOpenAI
import instructor
from pydantic import BaseModel

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
instructor_client = instructor.patch(client)

class BusinessProfile(BaseModel):
    company_name: str
    industry: str
    # ... all fields with descriptions
    confidence_scores: dict[str, float]

async def extract_business_data(
    content: dict[str, str],
    form_data: dict
) -> BusinessProfile:
    """Extract structured data using instructor."""
    
    # Build prompt
    prompt = f"""
    Extract structured business information from the following sources:
    
    Website: {content.get('website', 'N/A')}
    LinkedIn: {content.get('linkedin', 'N/A')}
    Google: {content.get('google', 'N/A')}
    
    User provided:
    {form_data}
    
    For each field, also provide a confidence score 0-100.
    """
    
    # Call with structured output
    profile = await instructor_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a business data extraction expert."},
            {"role": "user", "content": prompt}
        ],
        response_model=BusinessProfile,
        temperature=0.1
    )
    
    return profile
```

**Token Tracking:**
```python
def track_tokens(response):
    """Track token usage for cost calculation."""
    usage = response.usage
    cost = (
        usage.prompt_tokens * 0.00015 / 1000 +  # Input: $0.15/1M
        usage.completion_tokens * 0.0006 / 1000  # Output: $0.60/1M
    )
    return cost
```

### 3. Redis Integration

**Job Queue (Celery):**
```python
# Celery configured in celery_app.py
from celery import Celery

celery_app = Celery('lead_gen', broker=settings.REDIS_URL)

@celery_app.task
def enrich_business(business_id: str):
    """Background task for enrichment."""
    # ... enrichment logic
```

**Rate Limiting:**
```python
import redis
from datetime import datetime, timedelta

redis_client = redis.from_url(settings.REDIS_URL)

def rate_limit(key: str, max_requests: int, window_seconds: int) -> bool:
    """
    Sliding window rate limiter.
    Returns True if allowed, False if rate limited.
    """
    now = datetime.now().timestamp()
    window_start = now - window_seconds
    
    # Remove old entries
    redis_client.zremrangebyscore(key, 0, window_start)
    
    # Count requests in window
    count = redis_client.zcard(key)
    
    if count >= max_requests:
        return False
    
    # Add current request
    redis_client.zadd(key, {str(now): now})
    redis_client.expire(key, window_seconds)
    
    return True
```

**Progress Tracking:**
```python
def update_job_progress(job_id: str, progress: int, message: str):
    """Store job progress in Redis."""
    redis_client.hset(
        f"job:{job_id}",
        mapping={
            'progress': progress,
            'message': message,
            'updated_at': datetime.now().isoformat()
        }
    )
    redis_client.expire(f"job:{job_id}", 3600)  # 1 hour TTL
```

### 4. WebSocket Integration

**Backend (Socket.io Server):**
```python
import socketio

sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins=settings.CORS_ORIGINS
)

@sio.on('subscribe_job')
async def handle_subscribe(sid, data):
    """Subscribe client to job updates."""
    job_id = data['job_id']
    await sio.enter_room(sid, f"job:{job_id}")

async def broadcast_job_progress(job_id: str, data: dict):
    """Broadcast progress to all subscribers."""
    await sio.emit(
        'job_progress',
        data,
        room=f"job:{job_id}"
    )

# Attach to FastAPI app
socket_app = socketio.ASGIApp(sio, app)
```

**Frontend (Socket.io Client):**
```typescript
// hooks/useJobProgress.ts
import { io, Socket } from 'socket.io-client'
import { useEffect, useState } from 'react'

export function useJobProgress(jobId: string) {
  const [progress, setProgress] = useState(0)
  const [status, setStatus] = useState('pending')
  const [message, setMessage] = useState('')
  
  useEffect(() => {
    const socket = io(process.env.NEXT_PUBLIC_WS_URL!)
    
    socket.emit('subscribe_job', { job_id: jobId })
    
    socket.on('job_progress', (data) => {
      setProgress(data.progress)
      setStatus(data.status)
      setMessage(data.message)
    })
    
    socket.on('job_complete', (data) => {
      setStatus('completed')
      setProgress(100)
    })
    
    return () => socket.disconnect()
  }, [jobId])
  
  return { progress, status, message }
}
```

---

## Deployment Architecture

### Infrastructure Layout

```
┌─────────────────────────────────────────────────────────┐
│                    VERCEL (Free Tier)                    │
│                                                          │
│  ┌────────────────────────────────────────────┐        │
│  │         Next.js Frontend                    │        │
│  │  - Server Components                        │        │
│  │  - API Proxies                             │        │
│  │  - Static Assets (CDN)                     │        │
│  └────────────────────────────────────────────┘        │
│                                                          │
│  Auto-scaling, Global CDN, HTTPS included               │
└─────────────────────────────────────────────────────────┘
                           │
                           │ HTTPS/WSS
                           ↓
┌─────────────────────────────────────────────────────────┐
│          DigitalOcean Bangalore Droplet                  │
│          2 vCPU, 4GB RAM - $12/month                    │
│                                                          │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │   Nginx     │  │   FastAPI    │  │    Redis     │  │
│  │  (Reverse   │→ │   (Uvicorn   │→ │  (Queue +    │  │
│  │   Proxy)    │  │   4 workers) │  │   Cache)     │  │
│  └─────────────┘  └──────────────┘  └──────────────┘  │
│                           │                              │
│                           ↓                              │
│                   ┌──────────────┐                      │
│                   │    Celery    │                      │
│                   │   Workers    │                      │
│                   │ (4 concurrent)│                     │
│                   └──────────────┘                      │
│                                                          │
│  Docker Compose orchestration                           │
└─────────────────────────────────────────────────────────┘
                           │
                           │ PostgreSQL
                           ↓
┌─────────────────────────────────────────────────────────┐
│                 Supabase (Free Tier)                     │
│                                                          │
│  - PostgreSQL Database (500MB)                          │
│  - Authentication                                       │
│  - Row-Level Security                                   │
│  - Automatic Backups                                    │
│  - 50K monthly active users                             │
└─────────────────────────────────────────────────────────┘
```

### Docker Compose Setup

**docker-compose.yml:**
```yaml
version: '3.8'

services:
  # Nginx reverse proxy
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/nginx/ssl:ro
    depends_on:
      - api
    restart: always

  # FastAPI backend
  api:
    build: ./backend
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - SUPABASE_KEY=${SUPABASE_KEY}
      - REDIS_URL=redis://redis:6379/0
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - JWT_SECRET_KEY=${JWT_SECRET_KEY}
    depends_on:
      - redis
    restart: always
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

  # Celery workers
  worker:
    build: ./backend
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - REDIS_URL=redis://redis:6379/0
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      - redis
    restart: always
    command: celery -A app.celery_app worker --concurrency=4 --loglevel=info

  # Celery beat (for scheduled tasks)
  beat:
    build: ./backend
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
    restart: always
    command: celery -A app.celery_app beat --loglevel=info

  # Redis
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    restart: always
    command: redis-server --appendonly yes

  # Flower (Celery monitoring)
  flower:
    build: ./backend
    ports:
      - "5555:5555"
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
    restart: always
    command: celery -A app.celery_app flower --port=5555

volumes:
  redis_data:
```

### Nginx Configuration

```nginx
upstream fastapi_backend {
    server api:8000;
}

server {
    listen 80;
    server_name api.yourdomain.com;
    
    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;
    
    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    
    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    
    # API endpoints
    location /api/ {
        proxy_pass http://fastapi_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
    
    # WebSocket
    location /socket.io/ {
        proxy_pass http://fastapi_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }
    
    # Health check
    location /health {
        proxy_pass http://fastapi_backend;
        access_log off;
    }
}
```

### Deployment Scripts

**deploy.sh:**
```bash
#!/bin/bash
set -e

echo "🚀 Deploying to production..."

# Pull latest code
git pull origin main

# Build and restart services
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# Wait for health check
echo "⏳ Waiting for services..."
sleep 10

# Health check
if curl -f http://localhost/health; then
    echo "✅ Deployment successful!"
else
    echo "❌ Health check failed!"
    docker-compose logs --tail=50
    exit 1
fi

# Show logs
docker-compose logs -f
```

### Monitoring & Alerts

**Health Checks:**
- UptimeRobot: Monitor `/health` endpoint every 5 minutes
- Alert channels: Email + Slack webhook

**Error Tracking:**
- Sentry integration in backend
- Frontend error boundary with Sentry

**Metrics:**
- Celery Flower UI: http://your-server:5555
- Track in DB: Job success rate, avg duration, cost per lead
- Daily reports via scheduled task

---

## Error Handling

### Strategy

**Three Layers:**
1. **Input Validation:** Pydantic schemas catch malformed requests
2. **Business Logic:** Service layer throws typed exceptions
3. **Global Handler:** FastAPI exception handlers return consistent errors

**Exception Hierarchy:**
```python
class AppException(Exception):
    """Base exception."""
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code

class ValidationError(AppException):
    """400 - Invalid input."""
    def __init__(self, message: str, details: list = None):
        super().__init__(message, 400)
        self.details = details

class NotFoundError(AppException):
    """404 - Resource not found."""
    def __init__(self, resource: str, id: str):
        super().__init__(f"{resource} {id} not found", 404)

class UnauthorizedError(AppException):
    """401 - Authentication required."""
    def __init__(self):
        super().__init__("Authentication required", 401)

class ForbiddenError(AppException):
    """403 - Insufficient permissions."""
    def __init__(self):
        super().__init__("Insufficient permissions", 403)

class RateLimitError(AppException):
    """429 - Rate limit exceeded."""
    def __init__(self, retry_after: int):
        super().__init__("Rate limit exceeded", 429)
        self.retry_after = retry_after

class ExternalServiceError(AppException):
    """502 - External service failure."""
    def __init__(self, service: str):
        super().__init__(f"{service} unavailable", 502)
```

**Global Exception Handler:**
```python
from fastapi import Request
from fastapi.responses import JSONResponse

@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.__class__.__name__.upper(),
                "message": exc.message,
                "details": getattr(exc, 'details', None),
                "request_id": request.state.request_id
            }
        }
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
                "request_id": request.state.request_id
            }
        }
    )
```

### Scraper Error Handling

**Retry Strategy:**
```python
async def scrape_with_retry(scraper_func, max_retries=3):
    """Execute scraper with exponential backoff."""
    delays = [5, 15, 45]  # seconds
    
    for attempt in range(max_retries):
        try:
            return await scraper_func()
        except ScraperBlocked:
            if attempt < max_retries - 1:
                await asyncio.sleep(delays[attempt])
            else:
                raise
        except ScraperTimeout:
            logger.warning(f"Timeout on attempt {attempt + 1}")
            if attempt < max_retries - 1:
                await asyncio.sleep(delays[attempt])
            else:
                return []  # Return empty results
        except Exception as e:
            logger.error(f"Scraper error: {e}")
            return []  # Fail gracefully
```

**Partial Results:**
```python
def aggregate_scraper_results(results: dict[str, list[Lead]]) -> list[Lead]:
    """
    Combine results from multiple scrapers.
    If one scraper fails, still return results from others.
    """
    all_leads = []
    errors = []
    
    for source, leads in results.items():
        if isinstance(leads, Exception):
            errors.append(f"{source}: {str(leads)}")
        else:
            all_leads.extend(leads)
    
    if errors and not all_leads:
        raise AllScrapersFailed(errors)
    
    return all_leads, errors
```

---

## Testing Strategy

### Unit Tests

**Coverage Goals:**
- Services: 90%
- Scrapers: 80%
- Utilities: 95%

**Example:**
```python
# tests/unit/test_scoring_service.py
import pytest
from app.services.scoring_service import calculate_lead_score

def test_calculate_lead_score_perfect():
    lead = Lead(
        company_name="Test Corp",
        phone="9876543210",
        email="contact@testcorp.com",
        website="https://testcorp.com",
        linkedin_url="https://linkedin.com/company/testcorp",
        contact_person="John Doe",
        city="Mumbai",
        industry="IT Services",
        email_valid=True,
        phone_valid=True,
        website_active=True
    )
    
    profile = BusinessProfile(
        target_industries=["IT Services"],
        geographic_focus=["Mumbai"],
        target_company_size="50-200"
    )
    
    score = calculate_lead_score(lead, profile, default_rules)
    
    assert score >= 85  # High score for complete, matching lead

def test_calculate_lead_score_incomplete():
    lead = Lead(
        company_name="Test Corp",
        phone="9876543210"
    )
    
    score = calculate_lead_score(lead, profile, default_rules)
    
    assert score < 50  # Low score for incomplete lead
```

### Integration Tests

**Test Scraper Integration:**
```python
# tests/integration/test_google_maps_scraper.py
import pytest
from app.scrapers.google_maps_scraper import GoogleMapsScraper

@pytest.mark.integration
async def test_google_maps_scraper():
    scraper = GoogleMapsScraper(config=test_config)
    
    query = SearchQuery(
        keywords="coffee shop",
        location="Mumbai",
        limit=10
    )
    
    leads = await scraper.search(query)
    
    assert len(leads) > 0
    assert all(lead.company_name for lead in leads)
    assert all(lead.phone or lead.website for lead in leads)
```

**Test API Endpoints:**
```python
# tests/integration/test_api.py
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_business(client: AsyncClient, auth_token: str):
    response = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "company_name": "Test Business",
            "industry": "Technology",
            "target_customer": "SMBs looking for software solutions",
            "offerings": "Web development and consulting services"
        }
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data['business']['company_name'] == "Test Business"
    assert data['job_id'] is not None
```

### End-to-End Tests

**User Journey:**
```python
# tests/e2e/test_onboarding_flow.py
@pytest.mark.e2e
async def test_complete_onboarding_flow():
    # 1. Sign up
    user = await auth.signup("test@example.com", "password123")
    
    # 2. Create business
    business = await businesses.create({
        "company_name": "E2E Test Corp",
        "industry": "Consulting",
        # ...
    })
    
    # 3. Wait for enrichment
    await wait_for_job_completion(business.enrichment_job_id, timeout=120)
    
    # 4. Verify enriched data
    enriched = await businesses.get(business.id)
    assert enriched.enrichment_status == "completed"
    assert enriched.quality_score > 50
    
    # 5. Generate leads
    job = await leads.generate(business.id, settings={
        "target_count": 50,
        "schedule_type": "manual"
    })
    
    # 6. Wait for completion
    await wait_for_job_completion(job.id, timeout=600)
    
    # 7. Verify leads in CRM
    leads_list = await leads.list(business_id=business.id)
    assert len(leads_list) >= 30  # At least 60% success rate
```

---

## Data Models

### Pydantic Schemas

**Business:**
```python
from pydantic import BaseModel, Field, HttpUrl
from typing import Optional
from datetime import datetime

class BusinessCreate(BaseModel):
    workspace_id: str
    company_name: str = Field(min_length=2, max_length=100)
    industry: str
    target_customer: str = Field(min_length=50, max_length=500)
    offerings: str = Field(min_length=50, max_length=500)
    website_url: Optional[HttpUrl] = None
    company_size: Optional[str] = None
    geographic_focus: Optional[list[str]] = None
    additional_context: Optional[str] = None
    document_urls: Optional[list[str]] = None

class BusinessResponse(BaseModel):
    id: str
    workspace_id: str
    company_name: str
    industry: Optional[str]
    # ... all fields
    enrichment_status: str
    quality_score: Optional[int]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
```

**Lead:**
```python
class LeadResponse(BaseModel):
    id: str
    business_id: str
    company_name: str
    contact_person_name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    website: Optional[str]
    linkedin_url: Optional[str]
    # ... all fields
    lead_score: int
    lead_tier: str
    pipeline_stage: str
    email_valid: bool
    phone_valid: bool
    website_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class LeadGenRequest(BaseModel):
    business_id: str
    settings: LeadGenSettings

class LeadGenSettings(BaseModel):
    target_count: int = Field(ge=50, le=200)
    schedule_type: str = Field(pattern="^(manual|daily|weekly)$")
    schedule_time: Optional[str] = None
    geographic_filters: list[str] = []
    industry_inclusions: list[str] = []
    industry_exclusions: list[str] = []
    minimum_score: int = Field(ge=40, le=100, default=60)
    require_email: bool = True
    require_phone: bool = True
    require_linkedin: bool = False
```

---

## Security Considerations

### Authentication & Authorization

**JWT Structure:**
```json
{
  "sub": "user-uuid",
  "email": "user@example.com",
  "workspace_id": "workspace-uuid",
  "role": "owner",
  "exp": 1702466400
}
```

**Middleware:**
```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer()

async def get_current_user(token: str = Depends(security)):
    """Extract and verify JWT token."""
    try:
        payload = jwt.decode(
            token.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        user_id = payload['sub']
        return user_id
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid token")
```

### Input Validation

**All inputs validated via Pydantic:**
- Length constraints
- Format validation (email, URL, phone)
- Type checking
- Required fields enforcement

### Rate Limiting

**Per-user limits:**
- 100 requests/minute per user
- 1000 requests/minute per workspace
- 10 lead generation jobs/day for trial users

### Data Security

**At Rest:**
- Supabase handles encryption
- RLS policies enforce multi-tenancy

**In Transit:**
- HTTPS only (enforced by Nginx)
- Secure WebSocket (WSS)

**Secrets Management:**
- Environment variables only
- Never commit .env files
- Rotate API keys quarterly

---

## Performance Optimization

### Database

**Indexes:**
```sql
-- Already created in schema
CREATE INDEX idx_leads_search ON leads USING GIN(search_vector);
CREATE INDEX idx_leads_score ON leads(lead_score DESC);
```

**Query Optimization:**
```python
# Use connection pooling
pool = await asyncpg.create_pool(
    settings.DATABASE_URL,
    min_size=5,
    max_size=20
)

# Batch inserts
await pool.executemany(
    """
    INSERT INTO leads (...) VALUES ($1, $2, ...)
    """,
    [(lead1_data), (lead2_data), ...]
)
```

### Caching

**Redis Caching:**
```python
async def get_business_with_cache(business_id: str) -> Business:
    """Get business with Redis cache."""
    cache_key = f"business:{business_id}"
    
    # Try cache
    cached = await redis.get(cache_key)
    if cached:
        return Business.parse_raw(cached)
    
    # Fetch from DB
    business = await db.fetch_business(business_id)
    
    # Store in cache (5 min TTL)
    await redis.setex(
        cache_key,
        300,
        business.json()
    )
    
    return business
```

### Frontend Optimization

**Code Splitting:**
```typescript
// Dynamic imports for heavy components
const LeadGenSettings = dynamic(
  () => import('@/components/leads/LeadGenSettings'),
  { loading: () => <Spinner /> }
)
```

**Image Optimization:**
```typescript
import Image from 'next/image'

<Image
  src="/logo.png"
  alt="Logo"
  width={200}
  height={50}
  priority
/>
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Before writing properties, I need to analyze which acceptance criteria from the requirements are suitable for property-based testing. Let me perform the prework analysis.


### Property 1: Password Validation Acceptance

*For any* string input, the password validation function SHALL correctly accept passwords with 8+ characters containing at least one uppercase, one lowercase, and one number, and reject all other strings.

**Validates: Requirements 1.5**

### Property 2: Business Name Length Validation

*For any* string input, the business name validator SHALL accept strings with length 2-100 characters (inclusive) and reject all other strings.

**Validates: Requirements 3.3**

### Property 3: Description Length Validation

*For any* string input, the description validator SHALL accept strings with length 50-500 characters (inclusive) and reject all other strings.

**Validates: Requirements 3.4**

### Property 4: URL Format Validation

*For any* string input, the URL validator SHALL accept strings matching valid HTTP/HTTPS URL format according to RFC 3986 and reject all other strings.

**Validates: Requirements 3.5**

### Property 5: Scraper Retry Behavior

*For any* scraper failure scenario, the retry mechanism SHALL attempt exactly 3 retries with exponential backoff delays of 5, 15, and 45 seconds before final failure.

**Validates: Requirements 4.7**

### Property 6: Token Limit Enforcement

*For any* text input to LLM service, when token count exceeds 50,000 tokens, the system SHALL truncate or summarize the input to fit within the limit before processing.

**Validates: Requirements 6.12**

### Property 7: Lead Deduplication Within Batch

*For any* set of leads within a generation batch, the deduplication function SHALL remove all leads with identical fingerprints (normalized company name + phone), keeping only the first occurrence of each unique fingerprint.

**Validates: Requirements 11.10**

### Property 8: Email Format Validation

*For any* string input, the email validator SHALL accept strings matching valid email format (local@domain with proper RFC 5322 structure) and reject all other strings including disposable email domains.

**Validates: Requirements 16.1**

### Property 9: Indian Phone Number Validation

*For any* string input, the phone validator SHALL accept 10-digit strings starting with 6, 7, 8, or 9 (with or without +91 country code) and reject all other formats.

**Validates: Requirements 16.3**

### Property 10: Lead Score Range Constraint

*For any* lead data input, the quality scoring algorithm SHALL produce a score between 0 and 100 (inclusive), never exceeding these bounds regardless of input data quality.

**Validates: Requirements 17.1**

### Property 11: Lead Tier Assignment Consistency

*For any* lead score value, the tier assignment SHALL be "hot" when score >= 80, "warm" when 60 <= score < 80, and "cold" when score < 60, with no overlaps or gaps in the ranges.

**Validates: Requirements 17.6, 17.7, 17.8**

### Property 12: Fingerprint Generation Consistency

*For any* company name and phone number pair, generating the fingerprint multiple times SHALL always produce the same MD5 hash value, demonstrating deterministic fingerprint generation.

**Validates: Requirements 18.1**

### Property 13: Company Name Normalization Idempotence

*For any* company name string, applying normalization (lowercase + special character removal) multiple times SHALL produce the same result as applying it once (normalization is idempotent).

**Validates: Requirements 18.2**

### Property 14: Task Retry Behavior

*For any* failed background task, the system SHALL retry exactly 2 times with exponential backoff before marking the task as permanently failed.

**Validates: Requirements 19.10**

### Property 15: Strategy Serialization Round-Trip

*For any* valid LeadGenStrategy object, serializing to JSON then deserializing back SHALL produce an equivalent object with all fields preserved (round-trip property).

**Validates: Requirements 25.7**

---

## Error Handling

(continued from earlier section...)

---

## Testing Strategy

### Unit Tests

The system uses a **dual testing approach** combining unit tests and property-based tests:

**Unit Tests** cover:
- Specific examples demonstrating correct behavior
- Integration points between components  
- Edge cases and error conditions
- API endpoint request/response validation

**Property-Based Tests** cover:
- Universal properties that hold for all inputs
- Validation logic (password, email, phone, URL, length constraints)
- Scoring and deduplication algorithms
- Serialization round-trips
- Retry and timeout behaviors

**Property Test Configuration:**
- Library: **Hypothesis** (Python) for backend property tests
- Minimum **100 iterations** per property test (due to randomization)
- Each test tagged with: `# Feature: mvp-implementation, Property X: [property text]`

**Example Property Test:**
```python
from hypothesis import given, strategies as st

# Feature: mvp-implementation, Property 1: Password Validation Acceptance
@given(st.text(min_size=8, max_size=50))
def test_password_validation_property(password: str):
    """
    Property: For any string >= 8 chars with uppercase, lowercase, and digit,
    validation should pass. All others should fail.
    """
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    
    expected_valid = has_upper and has_lower and has_digit
    actual_valid = validate_password(password)
    
    assert actual_valid == expected_valid

# Feature: mvp-implementation, Property 10: Lead Score Range Constraint
@given(
    st.builds(Lead,
        company_name=st.text(min_size=1),
        email=st.emails() | st.none(),
        phone=st.text() | st.none(),
        # ... other fields with random strategies
    )
)
def test_lead_score_range_property(lead: Lead):
    """
    Property: For any lead data, score must be 0-100.
    """
    score = calculate_lead_score(lead, test_profile, test_rules)
    assert 0 <= score <= 100

# Feature: mvp-implementation, Property 15: Strategy Serialization Round-Trip
@given(
    st.builds(LeadGenStrategy,
        search_queries=st.lists(st.text()),
        lead_schema=st.dictionaries(st.text(), st.text()),
        # ... other fields
    )
)
def test_strategy_roundtrip_property(strategy: LeadGenStrategy):
    """
    Property: For any valid strategy, parse -> serialize -> parse = original.
    """
    json_str = strategy.json()
    parsed = LeadGenStrategy.parse_raw(json_str)
    assert parsed == strategy
```

**Unit Test Examples:**
```python
# Specific examples (not properties)
def test_create_business_valid():
    """Example: Creating business with valid data succeeds."""
    response = client.post("/api/v1/businesses", json={
        "company_name": "Test Corp",
        "industry": "Technology",
        # ...
    })
    assert response.status_code == 201

def test_lead_score_empty_lead():
    """Edge case: Empty lead gets minimum score."""
    lead = Lead(company_name="Test")
    score = calculate_lead_score(lead, profile, rules)
    assert score < 30
```

### Integration Tests

Integration tests verify:
- Supabase Auth integration (1.1, 1.2)
- Database RLS policies (2.3)
- LLM API calls with timeout (6.11)
- Background job processing (19.*)
- Scraper execution against real sources
- End-to-end API workflows

**Example:**
```python
@pytest.mark.integration
async def test_enrichment_integration():
    """Integration: Business enrichment completes successfully."""
    business = await create_business(test_data)
    job_id = business.enrichment_job_id
    
    # Wait for completion (max 2 mins)
    result = await wait_for_job(job_id, timeout=120)
    
    assert result.status == "completed"
    
    enriched = await get_business(business.id)
    assert enriched.enrichment_status == "completed"
    assert enriched.quality_score is not None
```

### End-to-End Tests

E2E tests cover complete user journeys:
- Sign up → Onboard business → Generate leads → View in CRM
- Multi-user workspace collaboration
- Scheduled lead generation
- Bulk operations

**Coverage Goals:**
- Property tests: 15 properties (from design)
- Unit tests: 90% coverage for services, 80% for scrapers
- Integration tests: All external service integrations
- E2E tests: 3 critical user journeys

---

## Non-Functional Requirements

### Performance

**Response Times:**
- API endpoints: < 200ms (p95)
- Dashboard load: < 2s on broadband
- Search/filter: < 500ms
- WebSocket message delivery: < 100ms

**Throughput:**
- 100 concurrent users per droplet
- 1000 API requests/min per workspace
- 10 concurrent lead generation jobs

**Scalability:**
- Horizontal: Add more Celery workers
- Vertical: Upgrade droplet (4 vCPU, 8GB RAM = $24/mo)
- Database: Supabase scales to 500K rows free tier

### Reliability

**Uptime Target:** 99.5% (< 3.6 hours downtime/month)

**Backup Strategy:**
- Database: Supabase automatic daily backups
- Configuration: Git repository
- Uploaded files: Cloudflare R2 (optional)

**Disaster Recovery:**
- RTO (Recovery Time Objective): 2 hours
- RPO (Recovery Point Objective): 24 hours
- Restore from Supabase backup

### Security

See `security/SECURITY.md` and `security/threat-model.md` for comprehensive details.

**Key Measures:**
- HTTPS only
- JWT authentication with 30-min expiry
- Row-level security (multi-tenancy)
- Rate limiting (100 req/min per user)
- Input validation (Pydantic schemas)
- Secrets in environment variables only
- Regular dependency updates

### Monitoring

**Metrics Tracked:**
- API response times (percentiles)
- Error rates by endpoint
- Job success/failure rates
- Scraper health per source
- Cost per lead
- Database query performance

**Alerting:**
- API downtime (> 1 min)
- Error rate spike (> 5% errors)
- Job failure rate (> 20% failures)
- Disk space (> 80% full)
- High costs (> $5/day on trial)

**Tools:**
- UptimeRobot: Health check monitoring
- Sentry: Error tracking
- Flower: Celery job monitoring
- PostgreSQL logs: Slow queries

---

## Deployment Checklist

### Pre-Deployment

- [ ] All environment variables configured
- [ ] SSL certificates obtained (Let's Encrypt)
- [ ] Domain DNS configured
- [ ] Supabase project created and configured
- [ ] OpenAI API key generated
- [ ] Secrets rotated (new JWT secret for production)

### Deployment Steps

1. **Provision Infrastructure:**
   ```bash
   # Create DigitalOcean droplet (Bangalore region)
   # Install Docker + Docker Compose
   ```

2. **Clone Repository:**
   ```bash
   git clone https://github.com/your-repo/lead-gen-saas.git
   cd lead-gen-saas
   ```

3. **Configure Environment:**
   ```bash
   cp .env.example .env
   nano .env  # Fill in production values
   ```

4. **Deploy Backend:**
   ```bash
   docker-compose -f docker-compose.prod.yml up -d
   ```

5. **Deploy Frontend:**
   ```bash
   cd frontend
   vercel --prod
   ```

6. **Verify Health:**
   ```bash
   curl https://api.yourdomain.com/health
   ```

7. **Configure Monitoring:**
   - Add health check to UptimeRobot
   - Configure Sentry DSN
   - Set up Slack alerts

### Post-Deployment

- [ ] Verify authentication flow
- [ ] Test business onboarding
- [ ] Run sample lead generation
- [ ] Check CRM functionality
- [ ] Monitor logs for 24 hours
- [ ] Load test with 50 concurrent users

---

## Open Questions

1. **Proxy Strategy:** Use residential proxies ($20/month) or rely on rate limiting and delays?
   - **Recommendation:** Start without proxies, add if scrapers get blocked

2. **File Storage:** Cloudflare R2 or local VPS storage for MVP?
   - **Recommendation:** Local storage for MVP (saves $5/month), migrate to R2 when scaling

3. **Caching Strategy:** How aggressive should caching be?
   - **Recommendation:** Cache business profiles (5 min TTL), skip caching leads (real-time updates)

4. **Search Implementation:** PostgreSQL full-text search or Algolia?
   - **Recommendation:** PostgreSQL FTS for MVP, evaluate Algolia if search becomes bottleneck

5. **Email Sending:** Supabase Auth emails only or add Resend/SendGrid?
   - **Recommendation:** Supabase for auth emails (MVP), add transactional email service in Phase 2

---

## Future Enhancements (Out of Scope for MVP)

**Phase 2 Features:**
- AI voice calling for lead follow-up
- WhatsApp chatbot integration
- Email campaign automation
- Advanced analytics dashboard
- CRM integrations (Salesforce, HubSpot)
- Mobile apps (iOS, Android)
- Multi-language support
- Custom scraper builder (no-code)
- Lead enrichment via third-party APIs
- A/B testing for outreach messages

**Technical Debt to Address:**
- Migrate to microservices if job queue becomes bottleneck
- Add Elasticsearch for advanced search
- Implement GraphQL API (alongside REST)
- Add comprehensive E2E test suite
- Set up CI/CD pipeline with automated tests
- Implement blue-green deployments

---

## Summary

This design provides a **production-ready, cost-optimized MVP** with:

✅ **Clear architecture:** Next.js + FastAPI + Supabase + Celery  
✅ **Detailed API specification:** 25+ endpoints with schemas  
✅ **Complete database schema:** 7 tables with indexes and RLS  
✅ **Core algorithms:** Scoring, deduplication, validation  
✅ **15 correctness properties:** Testable with property-based tests  
✅ **Deployment plan:** Docker Compose + Vercel  
✅ **Cost target:** $12/month infrastructure, <$1/trial customer  

**Next Steps:**
1. Set up project repositories (frontend + backend)
2. Initialize database schema in Supabase
3. Implement authentication module
4. Build onboarding form + enrichment pipeline
5. Develop scraper modules
6. Create CRM interface
7. Write tests (property + unit + integration)
8. Deploy to production
9. Monitor and iterate

**Estimated Development Time:** 6-8 weeks with 1-2 developers

---

**Document Version History:**

- v1.0 (2024-12-13): Initial design for MVP implementation
