# Product Requirements Document: Business Onboarding & Enrichment System

**Version:** 1.0  
**Status:** FINALIZED  
**Last Updated:** 2026-12-13  
**Owner:** Product Team  

---

## 1. Executive Summary

### 1.1 Problem Statement
Businesses currently spend significant resources (4-5 employees) on manual lead generation, calling, and follow-up processes. This is expensive, time-consuming, and inefficient.

### 1.2 Solution Overview
An AI-powered SaaS platform that automates the entire lead generation and follow-up process. The first critical component is the **Business Onboarding & Enrichment System**, which captures comprehensive business information and automatically enriches it through intelligent web research.

### 1.3 Success Metrics
- **Onboarding completion rate:** >85% of users complete the initial form
- **Data quality score:** >90% of extracted fields are accurate (validated against user corrections)
- **Enrichment success rate:** >95% of businesses get successfully enriched data
- **Time to enrichment:** <5 minutes from form submission to structured data ready
- **Follow-up engagement:** <15% of users need follow-up (indicating good initial data capture)

---

## 2. User Personas

### 2.1 Primary Users

**Persona 1: Solo Business Owner (Sarah)**
- Runs a small consulting business
- Tech-savvy but time-poor
- Needs leads but can't afford a sales team
- Values: Simplicity, low cost, automation

**Persona 2: Sales Manager (Michael)**
- Works at a mid-size company
- Manages a sales team of 3-5 people
- Frustrated with manual lead qualification
- Values: Efficiency, ROI, scalability

**Persona 3: Agency Owner (Priya)**
- Manages lead gen for 10+ clients
- Needs multi-client management
- Resells lead gen services
- Values: White-label potential, bulk operations, reporting

---

## 3. User Journey

### 3.1 Happy Path

```
1. User Sign-up & Authentication
   ↓
2. Initial Onboarding Form
   - Standard fields: name, website, industry, target customer, offerings
   - Optional fields: documents, links, additional context
   - Clear messaging: "More info = better results"
   ↓
3. Form Submission
   ↓
4. Background Enrichment Starts
   - User redirected to dashboard (free exploration)
   - Progress indicator visible: "Analyzing your business... 2-3 mins"
   ↓
5. Web Enrichment Process (Parallel)
   a. Website scraping
   b. Google search & news
   c. Social media scraping (LinkedIn, Twitter, FB)
   d. Review sites & directories
   ↓
6. LLM Data Extraction
   - Parse all collected data
   - Extract into structured schema
   - Calculate confidence scores per field
   ↓
7. Gap Analysis
   - LLM identifies missing critical data
   - Decides if follow-up needed
   ↓
8A. No Follow-up Needed (High Confidence)
   - Auto-approve data
   - Mark business profile as "Complete"
   - Proceed to Step 2 (Lead Gen Planning)
   
8B. Follow-up Needed (Gaps Exist)
   - Generate smart dynamic form
   - Show only mandatory missing fields
   - User fills follow-up (max 1 round)
   - Re-process and proceed to 8A
   ↓
9. Data Stored & Ready
   - Structured data in database
   - User can edit/review anytime
   - System ready for lead generation phase
```

### 3.2 Alternative Paths

**Path A: Web Scraping Fails**
- System retries with exponential backoff (3 attempts)
- If still fails, marks data source as "unavailable"
- Notifies user: "We couldn't access [source]. Please provide [specific info] manually"
- User can provide via inline edit or ignore

**Path B: Low Confidence Data**
- LLM confidence score <70% for critical fields
- System shows extracted data with warning: "Please review - we're not confident about these details"
- User corrects/confirms
- System learns from corrections (future improvement)

**Path C: User Skips Optional Fields**
- Minimal data provided
- Enrichment proceeds but with lower quality
- Follow-up form has more fields
- If user skips follow-up mandatory fields, block progression with clear message

---

## 4. Detailed Feature Requirements

### 4.1 Onboarding Form

#### 4.1.1 Standard Fields (Always Visible)

| Field | Type | Required | Validation | Help Text |
|-------|------|----------|------------|-----------|
| Business Name | Text | Yes | 2-100 chars | "Your company or brand name" |
| Website URL | URL | No | Valid URL format | "Your primary website (we'll analyze it)" |
| Industry | Dropdown + Custom | Yes | From predefined list | "Select your industry or add custom" |
| Target Customer | Textarea | Yes | 50-500 chars | "Describe your ideal customer in detail" |
| What You Offer | Textarea | Yes | 50-500 chars | "Products/services you sell" |

#### 4.1.2 Optional Fields (Collapsible Section)

**Section Header:** "🚀 More details = Better results (optional but recommended)"

| Field | Type | Required | Help Text |
|-------|------|----------|-----------|
| Company Size | Dropdown | No | "Number of employees or revenue range" |
| Geographic Focus | Multi-select | No | "Countries/regions you operate in" |
| Documents/PDFs | File upload | No | "Company deck, case studies, brochures" |
| Reference Links | Textarea | No | "Any online profiles, articles, portfolios" |
| Current Lead Sources | Tags | No | "Where do you currently find customers?" |
| Monthly Lead Target | Number | No | "How many leads do you need per month?" |
| Additional Context | Textarea | No | "Anything else we should know?" |

#### 4.1.3 UI/UX Requirements
- **Progress indicator:** Show "Step 1 of 3: Tell us about your business"
- **Auto-save:** Save draft every 30 seconds to prevent data loss
- **Tooltips:** Contextual help on hover for each field
- **Character counters:** Show remaining chars for text areas
- **File upload:** Support PDF, DOC, DOCX, TXT (max 10MB per file, 5 files total)
- **Responsive:** Mobile-friendly form design
- **Accessibility:** WCAG 2.1 AA compliant

### 4.2 Web Enrichment Engine

#### 4.2.1 Data Sources (Priority Order)

**Tier 1 (Critical - Always Scrape):**
1. **Company Website**
   - Homepage, About page, Services/Products pages
   - Contact page, Team page, Case studies
   - Extract: value proposition, offerings, company size hints, locations

2. **LinkedIn Company Page**
   - Company description, employee count, industry tags
   - Recent posts, company updates
   - Extract: company size, culture, recent news

3. **Google Search Results (First 3 pages)**
   - Company name + industry queries
   - Company name + "about" / "services" / "customers"
   - Extract: mentions, descriptions, news articles

**Tier 2 (Important - Best Effort):**
4. **Social Media**
   - Twitter/X profile & recent tweets
   - Facebook business page
   - Instagram (if consumer-facing)
   - Extract: brand voice, customer interactions, posting frequency

5. **Review Sites**
   - Google Business Profile reviews
   - Trustpilot, G2, Capterra (if SaaS)
   - Industry-specific review sites
   - Extract: customer pain points, strengths, weaknesses

6. **News & Articles**
   - Google News search
   - Industry publications
   - Press releases
   - Extract: recent developments, funding, partnerships

**Tier 3 (Nice-to-Have - If Available):**
7. **Company Directories**
   - Crunchbase, AngelList (for startups)
   - Local business directories
   - Chamber of commerce listings
   - Extract: funding, founder info, company age

#### 4.2.2 Scraping Strategy

**Approach:**
- **Custom scrapers:** Built with Playwright/Puppeteer for cost optimization
- **Fallback APIs:** Use third-party services (Firecrawl, Apify) if custom scraping fails
- **Rate limiting:** Respect robots.txt, implement delays between requests
- **Anti-bot bypass:** Rotate user agents, use residential proxies if needed
- **Caching:** Store raw scraped content for 30 days (avoid re-scraping)

**Error Handling:**
```
For each data source:
1. Attempt scrape with custom scraper
2. If fails (timeout, blocked, error), wait 5 seconds
3. Retry up to 3 times with exponential backoff (5s, 15s, 45s)
4. If still fails, try fallback API (if configured)
5. If all fails, log error and mark source as "unavailable"
6. Continue with other sources (don't block entire enrichment)
```

**Timeout Limits:**
- Website scraping: 30 seconds per page
- API calls: 15 seconds per request
- Total enrichment: 5 minutes max (then proceed with partial data)

#### 4.2.3 Document Processing

**Supported Formats:** PDF, DOC, DOCX, TXT

**Processing Pipeline:**
1. **Text Extraction**
   - PDF: Use PyPDF2 or pdfplumber
   - DOC/DOCX: Use python-docx
   - TXT: Direct read

2. **Content Parsing**
   - Extract plain text
   - Preserve structure (headings, lists)
   - Remove headers/footers/page numbers
   - Store raw text in database

3. **Future Enhancement (Phase 2):**
   - Chunk documents into semantic sections
   - Generate embeddings (OpenAI Ada-002)
   - Store in vector database (Pinecone/Weaviate)
   - Enable semantic search over documents

### 4.3 LLM Data Extraction

#### 4.3.1 Extraction Pipeline

**Step 1: Aggregate Data**
- Compile all scraped content (website, social, news, docs)
- Organize by source: `{source: "website", content: "...", url: "..."}`
- Total token limit: 50K tokens (summarize if exceeds)

**Step 2: Structured Extraction (GPT-4o)**

**Prompt Template:**
```
You are a business analyst extracting structured information.

INPUT DATA:
{aggregated_scraped_content}

EXTRACT the following fields with high accuracy:

1. Core Business Profile:
   - company_name (string)
   - industry (string)
   - sub_industry (string or null)
   - company_size (enum: "1-10", "11-50", "51-200", "201-500", "500+")
   - geographic_focus (array of strings)
   - website_url (string)
   - linkedin_url (string or null)
   - other_social_urls (object: {twitter: "", facebook: ""})

2. Products/Services:
   - primary_offerings (array of strings, max 5)
   - value_proposition (string, 100-200 words)
   - pricing_model (object: {type: "B2B|B2C|Both", model: "subscription|one-time|freemium|custom", price_range: "string"})

3. Target Customer:
   - customer_type (enum: "B2B", "B2C", "Both")
   - target_industries (array of strings, if B2B)
   - target_demographics (object: {age_range: "", income_level: "", interests: []}, if B2C)
   - customer_pain_points (array of strings, max 5)

4. Lead Gen Context:
   - current_lead_sources (array of strings)
   - ideal_lead_profile (string, description)
   - monthly_lead_target (number or null)

5. Additional:
   - competitors (array of strings, max 5)
   - unique_selling_points (array of strings, max 3)
   - tone_of_voice (enum: "formal", "casual", "technical", "friendly")

6. Confidence Scores:
   - For each extracted field, provide confidence (0-100)
   - Overall data quality score (0-100)

RULES:
- If data not found, set field to null (don't guess)
- Use exact terminology from source content
- Confidence <70 means uncertain (flag for review)
- Return valid JSON only

OUTPUT FORMAT:
{json_schema}
```

**Token Optimization:**
- Use `gpt-4o` for initial extraction (high accuracy)
- Use `gpt-4o-mini` for follow-up validation (cost savings)
- Implement response caching (deduplicate similar businesses)

#### 4.3.2 Confidence Scoring

**Field-Level Confidence:**
- **100:** Exact match found in official source (company website, LinkedIn)
- **90-99:** Strong evidence from multiple sources
- **70-89:** Found in one reliable source
- **50-69:** Inferred from context (flag for review)
- **<50:** No reliable data (set to null)

**Overall Quality Score:**
```
quality_score = (
    sum(confidence_scores) / num_fields * 0.7 +
    num_sources_scraped / total_sources * 0.3
) * 100
```

**Thresholds:**
- Quality >90: Auto-approve
- Quality 70-90: Request review for low-confidence fields only
- Quality <70: Request full review or mandatory follow-up

### 4.4 Follow-up System

#### 4.4.1 Gap Analysis Logic

**When to Trigger Follow-up:**
```python
def needs_followup(extracted_data, confidence_scores):
    critical_fields = [
        'company_name', 'industry', 'primary_offerings',
        'target_customer_type', 'ideal_lead_profile'
    ]
    
    # Check if any critical field is missing or low confidence
    for field in critical_fields:
        if extracted_data[field] is None:
            return True
        if confidence_scores[field] < 70:
            return True
    
    # Check overall quality
    if quality_score < 75:
        return True
    
    return False
```

**LLM Decides What to Ask:**

**Prompt Template:**
```
You are creating a follow-up questionnaire.

CURRENT DATA:
{extracted_data_with_confidence}

MISSING/UNCERTAIN FIELDS:
{fields_below_threshold}

CREATE a smart follow-up form with:
1. Mandatory fields (critical gaps that block lead generation)
2. Optional fields (would improve results but not critical)
3. Each field should have:
   - field_name
   - question_text (clear, concise)
   - field_type (text, dropdown, number, multiselect)
   - options (if dropdown/multiselect)
   - help_text
   - is_required (boolean)

RULES:
- Max 10 fields total (don't overwhelm user)
- Prioritize actionable data for lead generation
- Use conversational language
- Explain WHY we need this info

OUTPUT: JSON array of field definitions
```

#### 4.4.2 Dynamic Form Rendering

**UI Components:**
- Render form fields dynamically based on LLM output
- Show progress: "2 of 5 questions answered"
- Inline validation (required fields, format checks)
- Skip option for optional fields with warning: "Skipping may reduce lead quality"
- Context from previous answers (pre-fill where possible)

**Example Follow-up Form:**
```
Header: "Quick follow-up to optimize your lead generation"
Subtext: "We found most of your business info, just need a few clarifications (2-3 mins)"

[Mandatory Section]
1. Target Customer Industry *
   "Which industries do your ideal customers work in?"
   [Multi-select: Technology, Healthcare, Finance, Retail, ...]
   Why we ask: This helps us find the right leads for you.

2. Typical Deal Size *
   "What's your average sale value?"
   [Dropdown: <$1K, $1K-$10K, $10K-$50K, $50K+]
   Why we ask: Ensures we target businesses with appropriate budgets.

[Optional Section - Improve Results]
3. Geographic Limitations
   "Any locations you DON'T serve?"
   [Text field]
   
4. Customer Pain Points
   "What problems do your customers face before buying from you?"
   [Textarea]

[Submit Button: "Complete Setup →"]
[Secondary Link: "Skip for now (you can add this later)"]
```

#### 4.4.3 Enforcement Rules

- **1 follow-up maximum:** After user submits follow-up form, proceed regardless
- **Mandatory fields:** Cannot skip - block submission with inline error
- **Optional fields:** Can skip individually
- **Timeout:** If user doesn't complete follow-up in 7 days, send reminder email
- **Abandon handling:** After 14 days, mark profile as "Incomplete" but allow manual activation

### 4.5 Data Storage

#### 4.5.1 Database Schema (Conceptual)

**Table: businesses**
```sql
id                    UUID PRIMARY KEY
user_id               UUID FK (references users)
workspace_id          UUID FK (references workspaces)

-- Core fields
company_name          VARCHAR(255) NOT NULL
industry              VARCHAR(100)
sub_industry          VARCHAR(100)
company_size          ENUM('1-10', '11-50', '51-200', '201-500', '500+')
geographic_focus      JSONB  -- ["USA", "Canada", "UK"]

-- URLs
website_url           VARCHAR(500)
linkedin_url          VARCHAR(500)
social_urls           JSONB  -- {twitter: "", facebook: ""}

-- Products/Services
primary_offerings     JSONB  -- ["Consulting", "Training"]
value_proposition     TEXT
pricing_model         JSONB  -- {type: "B2B", model: "subscription"}

-- Target Customer
customer_type         ENUM('B2B', 'B2C', 'Both')
target_industries     JSONB
target_demographics   JSONB
customer_pain_points  JSONB

-- Lead Gen Context
current_lead_sources  JSONB
ideal_lead_profile    TEXT
monthly_lead_target   INTEGER

-- Additional
competitors           JSONB
unique_selling_points JSONB
tone_of_voice         VARCHAR(50)

-- Metadata
enrichment_status     ENUM('pending', 'in_progress', 'completed', 'failed')
quality_score         INTEGER  -- 0-100
confidence_scores     JSONB  -- field-level confidence
needs_followup        BOOLEAN
followup_completed    BOOLEAN

-- Timestamps
created_at            TIMESTAMP
updated_at            TIMESTAMP
enriched_at           TIMESTAMP
```

**Table: enrichment_sources**
```sql
id                UUID PRIMARY KEY
business_id       UUID FK
source_type       ENUM('website', 'linkedin', 'google', 'twitter', etc.)
url               VARCHAR(500)
raw_content       TEXT  -- Scraped content
scraped_at        TIMESTAMP
success           BOOLEAN
error_message     TEXT
```

**Table: uploaded_documents**
```sql
id                UUID PRIMARY KEY
business_id       UUID FK
file_name         VARCHAR(255)
file_type         VARCHAR(50)
file_size         INTEGER
storage_path      VARCHAR(500)  -- S3/GCS path
extracted_text    TEXT
uploaded_at       TIMESTAMP
```

**Table: followup_responses**
```sql
id                UUID PRIMARY KEY
business_id       UUID FK
questions         JSONB  -- LLM-generated questions
responses         JSONB  -- User answers
completed_at      TIMESTAMP
```

#### 4.5.2 Data Access Patterns

**Primary Queries:**
- Get business profile by ID (for dashboard)
- List all businesses for a user/workspace
- Filter businesses by enrichment status
- Search businesses by industry, size, location
- Audit trail: who edited what when

**Indexing Strategy:**
- Primary key: `id`
- Foreign keys: `user_id`, `workspace_id`
- Search: GIN index on JSONB fields (offerings, industries)
- Status queries: index on `enrichment_status`

### 4.6 Dashboard Experience

#### 4.6.1 During Enrichment

**Page Layout:**
```
[Top Bar]
- Logo
- Workspace selector (if multi-workspace)
- User menu

[Main Content Area]
- Welcome message: "Welcome, [Name]! We're analyzing [Business Name]..."
- Progress widget (top-right corner):
  ┌─────────────────────────────┐
  │ 🔄 Analyzing your business  │
  │ ⏱️  About 2 mins remaining   │
  │ [Progress bar: 60%]         │
  └─────────────────────────────┘

[Dashboard Sections - Freely Explorable]
- Left sidebar: Navigation (Dashboard, Leads, Campaigns, Settings)
- Center: 
  - "What's Next" card (grayed out, locked)
  - "Recent Activity" (empty state with helpful illustrations)
  - "Quick Actions" shortcuts (e.g., "Invite Team", "Connect Calendar")
- Right sidebar: Tips & tutorials (optional reading)

[Bottom]
- Status bar: "Setup in progress... You can explore around!"
```

**UX Principles:**
- No forced modals or blocking screens
- User can navigate freely (but locked features show "Complete setup first")
- Progress widget is always visible but non-intrusive
- If user navigates away, show notification when enrichment completes

#### 4.6.2 After Enrichment (Auto-Approve Path)

**Notification:**
```
✅ Your business profile is ready!
[View Profile] [Start Generating Leads →]
```

**Profile Page:**
- Display all extracted structured data
- Edit button on each section: "Not quite right? Click to edit"
- Confidence indicator (optional): "High confidence" badge
- Call-to-action: "Looks good? Let's find your leads →"

#### 4.6.3 After Enrichment (Review Required Path)

**Notification:**
```
⚠️ Please review your business profile
We need your confirmation on a few details before proceeding.
[Review Now →]
```

**Review Screen:**
- Show only fields with confidence <70
- Side-by-side: "We found this" vs. "Edit if incorrect"
- Quick approve/edit actions
- After review, proceed to auto-approve flow

---

## 5. Non-Functional Requirements

### 5.1 Performance
- **Page load time:** <2 seconds (p95)
- **Form submission:** <500ms response
- **Enrichment completion:** <5 minutes (p95)
- **API response time:** <300ms (p95)

### 5.2 Scalability
- Support 10,000 concurrent users
- Handle 1,000 enrichment jobs simultaneously
- Database: scale to 1M+ business profiles
- Job queue: handle 100K jobs/day

### 5.3 Reliability
- **Uptime:** 99.5% SLA
- **Data durability:** 99.999% (use managed DB backups)
- **Job retries:** Automatic retry with exponential backoff
- **Graceful degradation:** Partial enrichment better than total failure

### 5.4 Security
- **Authentication:** JWT tokens, secure password hashing (bcrypt)
- **Authorization:** Role-based access control (RBAC)
- **Data encryption:** At rest (database) and in transit (TLS)
- **API rate limiting:** 100 req/min per user, 1000 req/min per workspace
- **Input validation:** Sanitize all user inputs (prevent XSS, SQL injection)
- **File upload security:** Scan for malware, restrict file types

### 5.5 Compliance
- **GDPR:** Right to access, right to deletion, data portability
- **Data retention:** Store raw scraped data for 30 days, then delete
- **Privacy:** No selling of user data, clear privacy policy
- **Terms of Service:** Users agree that web scraping is legal in their jurisdiction

### 5.6 Accessibility
- **WCAG 2.1 AA compliance**
- Keyboard navigation support
- Screen reader compatibility
- Color contrast ratios >4.5:1

---

## 6. Out of Scope (For Phase 1)

**Not included in this release:**
- Lead generation engine (Step 2)
- AI voice calling system (Step 3)
- Email/WhatsApp outreach (Step 3)
- CRM lead management (Step 3)
- Marketing campaigns (Phase 2)
- Multi-language support
- Mobile apps (web-responsive only)
- White-label/reseller features
- Advanced analytics & reporting
- Integrations (Salesforce, HubSpot, etc.)

---

## 7. Open Questions & Decisions Needed

### 7.1 Technical Decisions
- [ ] **Database choice:** PostgreSQL (self-hosted) vs. Supabase (managed)?
- [ ] **Job queue:** Redis + Bull vs. AWS SQS vs. Google Cloud Tasks?
- [ ] **File storage:** AWS S3 vs. Google Cloud Storage vs. Cloudflare R2?
- [ ] **LLM provider fallback:** If OpenAI fails, use Anthropic Claude? Or fail gracefully?
- [ ] **Web scraping:** Build custom first, or start with third-party APIs?

### 7.2 Business Decisions
- [ ] **Pricing model:** Charge per business profile? Per enrichment? Subscription?
- [ ] **Free tier:** Allow X free enrichments per month?
- [ ] **Data refresh:** Should users be able to re-enrich a business profile? How often?
- [ ] **Multi-user workspaces:** Who pays? Owner only or per-seat pricing?

### 7.3 Product Decisions
- [ ] **Onboarding tutorial:** Skip entirely, or show interactive guide after enrichment?
- [ ] **Email notifications:** When to notify user (enrichment complete, follow-up needed)?
- [ ] **Mobile experience:** Responsive web is enough, or need dedicated mobile app?
- [ ] **Branding:** Logo, color scheme, copywriting tone?

---

## 8. Success Criteria & Launch Checklist

### 8.1 Definition of Done
- [ ] User can sign up and create an account
- [ ] User can submit onboarding form with all field types
- [ ] Background enrichment scrapes at least 3 data sources successfully
- [ ] LLM extracts structured data with >90% accuracy (tested on 50 sample businesses)
- [ ] Follow-up system triggers correctly based on data gaps
- [ ] Dynamic follow-up form renders and validates correctly
- [ ] Data is stored in database with proper schema
- [ ] Dashboard shows enrichment progress in real-time
- [ ] User can review/edit extracted data
- [ ] Error handling works (scraping failures, API timeouts, etc.)
- [ ] Multi-workspace support: user can create and switch between businesses
- [ ] All critical user paths tested (happy path, error paths)
- [ ] Security audit passed (authentication, authorization, input validation)
- [ ] Performance benchmarks met (<5 min enrichment, <2s page loads)
- [ ] Documentation complete (API docs, user guide, admin guide)

### 8.2 Beta Launch Criteria
- [ ] 20 beta users onboarded successfully
- [ ] <5% error rate in enrichment jobs
- [ ] User feedback collected via surveys
- [ ] Critical bugs fixed (P0/P1 only)
- [ ] Monitoring and alerting in place (uptime, error rates)

### 8.3 Public Launch Criteria
- [ ] All beta feedback addressed
- [ ] 100 test businesses enriched successfully
- [ ] Legal review complete (ToS, Privacy Policy)
- [ ] Payment integration live (Stripe/PayPal)
- [ ] Customer support system ready (email, chat)
- [ ] Marketing site live with clear messaging

---

## 9. Appendix

### 9.1 Example User Stories

**Story 1: Sarah the Solo Consultant**
> "As a solo consultant, I want to quickly provide my business details so that the system can start finding me leads without requiring hours of my time."

**Story 2: Michael the Sales Manager**
> "As a sales manager, I want the system to accurately understand my target customer profile so that the leads generated are high-quality and relevant to my sales team."

**Story 3: Priya the Agency Owner**
> "As an agency owner managing multiple clients, I want to onboard a new client business in under 10 minutes so that I can scale my operations efficiently."

### 9.2 Glossary
- **Enrichment:** Process of augmenting user-provided data with information scraped from the web
- **Confidence score:** 0-100 value indicating certainty of extracted data
- **Quality score:** Overall metric of business profile completeness and accuracy
- **Follow-up:** Additional questions asked to fill data gaps (max 1 round)
- **Workspace:** Container for one business profile (users can have multiple)
- **Structured data:** Information extracted into predefined schema fields (vs. raw text)

### 9.3 References
- [Similar Product: Clay.com - Data enrichment platform]
- [LLM Structured Output: OpenAI Function Calling Docs]
- [Web Scraping Best Practices: Scrapy Documentation]
- [Multi-Tenancy Patterns: AWS SaaS Architecture]

---

**Document End**
