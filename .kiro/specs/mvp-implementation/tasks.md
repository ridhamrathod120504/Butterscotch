# Implementation Plan: MVP Implementation

## Overview

Build a complete AI-powered lead generation SaaS platform with business onboarding, web enrichment, lead generation, and CRM management. The system automates lead generation to replace 4-5 manual workers.

**Tech Stack:** Next.js 15 + React 19 + TypeScript + FastAPI + Python 3.12 + Supabase + Celery + Redis

## Tasks

### Phase 1: Foundation & Infrastructure

- [x] 1.1 Setup project structure and repositories
  - Create monorepo with `frontend/` and `backend/` directories
  - Initialize Next.js 15 project with TypeScript, Tailwind CSS, and shadcn/ui
  - Initialize FastAPI project with Poetry and Python 3.12
  - Setup `.gitignore` for both projects
  - Create README with setup instructions
  - _Requirements: N/A (Initial setup)_

- [x] 1.2 Configure Supabase project and database schema
  - Create Supabase project (free tier)
  - Execute SQL schema for `workspaces`, `workspace_members`, `businesses`, `leads`, `lead_generation_batches`, `lead_generation_settings` tables
  - Configure Row-Level Security policies for multi-tenancy
  - Create indexes for performance (search_vector, fingerprint, scores)
  - Setup database connection in backend
  - _Requirements: 2.3, 2.7_

- [x] 1.3 Setup Redis and Celery job queue
  - Create `docker-compose.yml` with Redis service
  - Install Celery and configure broker connection
  - Create `backend/app/celery_app.py` with Celery app initialization
  - Setup task routing and concurrency (4 workers)
  - Test basic task execution
  - _Requirements: 19.1, 19.2, 19.3_

- [x] 1.4 Implement authentication with Supabase Auth
  - Create `/api/v1/auth.py` with signup, login, logout, refresh endpoints
  - Implement JWT token generation and validation
  - Create FastAPI dependency `get_current_user()` for auth middleware
  - Add password validation (8+ chars, uppercase, lowercase, digit)
  - Configure CORS for frontend origin
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_

- [x] 1.5 Write property test for password validation
  - **Property 1: Password Validation Acceptance**
  - **Validates: Requirements 1.5**
  - Use Hypothesis to test password validation logic accepts valid passwords and rejects invalid ones
  - Minimum 100 iterations per test
  - _Requirements: 1.5_

- [x] 1.6 Implement rate limiting with Redis
  - Create `utils/rate_limiter.py` with sliding window algorithm
  - Add middleware to track requests per user (100/min) and workspace (1000/min)
  - Return HTTP 429 with Retry-After header when exceeded
  - _Requirements: 27.1, 27.2, 27.3, 27.4, 27.5_

- [x] 1.7 Setup frontend authentication flow
  - Create auth pages: `app/(auth)/login/page.tsx` and `app/(auth)/signup/page.tsx`
  - Create Zustand store `stores/authStore.ts` for user state and token
  - Implement API client wrapper in `lib/api.ts` with token injection
  - Add protected route middleware for dashboard pages
  - _Requirements: 1.1, 1.2_

- [x] 1.8 Create dashboard layout and navigation
  - Create `app/(dashboard)/layout.tsx` with sidebar and header
  - Build `Sidebar.tsx` component with navigation links
  - Build `Header.tsx` component with user menu and logout
  - Setup workspace context in Zustand store
  - _Requirements: 2.1, 30.1_

### Phase 2: Business Onboarding & Enrichment

- [x] 2.1 Create business onboarding form UI
  - Build `app/(dashboard)/businesses/new/page.tsx` with multi-step form
  - Create form fields: company_name, industry, target_customer, offerings (required)
  - Add optional fields: website_url, company_size, geographic_focus, additional_context
  - Implement character counters for text areas (50-500 chars)
  - Add auto-save to localStorage every 30 seconds
  - _Requirements: 3.1, 3.2, 3.9, 3.10_

- [x] 2.2 Write property tests for form validation
  - **Property 2: Business Name Length Validation**
  - **Property 3: Description Length Validation**
  - **Property 4: URL Format Validation**
  - **Validates: Requirements 3.3, 3.4, 3.5**
  - Test business name length (2-100 chars), descriptions (50-500 chars), URL format
  - _Requirements: 3.3, 3.4, 3.5_

- [x] 2.3 Implement file upload for documents
  - Create `FileUpload.tsx` component with drag-and-drop
  - Validate file types (PDF, DOC, DOCX) and size (max 10MB per file, 5 files total)
  - Upload files to Supabase Storage or local VPS storage
  - Return file URLs to store in database
  - _Requirements: 3.6, 3.7_

- [x] 2.4 Create business API endpoints
  - Implement POST `/api/v1/businesses` to create business and trigger enrichment
  - Implement GET `/api/v1/businesses` to list businesses by workspace
  - Implement GET `/api/v1/businesses/:id` to get business details
  - Implement PATCH `/api/v1/businesses/:id` to update business
  - Create Pydantic schemas: `BusinessCreate`, `BusinessUpdate`, `BusinessResponse`
  - _Requirements: 3.8, 3.1_

- [x] 2.5 Implement document text extraction service
  - Create `utils/document_parser.py` with extraction functions
  - Use pdfplumber for PDF extraction
  - Use python-docx for DOC/DOCX extraction
  - Remove headers, footers, page numbers
  - Store raw files and extracted text in database
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_

- [x] 2.6 Build web scraping service for enrichment
  - Create `services/enrichment_service.py` with scraping orchestration
  - Implement website scraping using BeautifulSoup4
  - Implement Google search scraping for company info
  - Implement LinkedIn company page scraping using Playwright
  - Scrape Twitter, Facebook, Instagram profiles
  - Search Google News for company articles
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6_

- [x] 2.7 Implement scraper error handling and retries
  - Add retry logic with exponential backoff (5s, 15s, 45s)
  - Log errors and continue with other sources on failure
  - Enforce 5-minute timeout for all scraping
  - Respect robots.txt and implement 2-second delays
  - Rotate user agents across requests
  - _Requirements: 4.7, 4.8, 4.9, 4.10, 4.11_

- [x] 2.8 Write property test for scraper retry behavior
  - **Property 5: Scraper Retry Behavior**
  - **Validates: Requirements 4.7**
  - Test retry mechanism attempts exactly 3 retries with correct backoff delays
  - _Requirements: 4.7_

- [x] 2.9 Implement LLM data extraction service
  - Create `services/llm_service.py` with OpenAI client
  - Create Pydantic model `BusinessProfile` with all schema fields
  - Implement `extract_business_data()` using instructor library for structured output
  - Calculate confidence scores (0-100) for each extracted field
  - Calculate overall quality_score as weighted average
  - Handle 50,000 token limit with summarization
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9, 6.10, 6.11, 6.12_

- [x] 2.10 Write property test for token limit enforcement
  - **Property 6: Token Limit Enforcement**
  - **Validates: Requirements 6.12**
  - Test system truncates/summarizes inputs exceeding 50,000 tokens
  - _Requirements: 6.12_

- [x] 2.11 Create Celery task for business enrichment
  - Create `tasks/enrichment_tasks.py` with `enrich_business(business_id)` task
  - Update business status to "enriching"
  - Execute scraping from all sources in parallel
  - Aggregate scraped content and call LLM extraction
  - Store structured data in businesses table
  - Update status to "completed" or "pending_followup"
  - _Requirements: 4.1, 6.1, 19.6, 19.7, 19.8_

- [x] 2.12 Implement follow-up question system
  - Create `generate_follow_up_questions()` in LLM service
  - Trigger follow-up when quality_score < 75 or critical fields missing
  - Generate dynamic form with max 10 fields (mandatory/optional)
  - Create GET `/api/v1/businesses/:id/follow-up` endpoint
  - Create POST `/api/v1/businesses/:id/follow-up` to submit answers
  - Re-extract data incorporating new information
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8_

- [x] 2.13 Build follow-up form UI component
  - Create `FollowUpForm.tsx` with dynamic field rendering
  - Display mandatory fields with required markers
  - Show warning for skipping optional fields
  - Submit answers to backend API
  - Enforce maximum 1 follow-up round
  - _Requirements: 7.1, 7.3, 7.6_

- [x] 2.14 Setup WebSocket service for real-time progress
  - Install Socket.io in backend and configure ASGI app
  - Create WebSocket handlers: `subscribe_job`, `unsubscribe_job`
  - Implement progress broadcasting to subscribed clients
  - Create `lib/websocket.ts` Socket.io client in frontend
  - Build `EnrichmentProgress.tsx` component with progress bar
  - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7_

- [x] 2.15 Create dashboard home page with business stats
  - Build `app/(dashboard)/page.tsx` with stats cards
  - Display business profile completion status
  - Show enrichment progress indicator if running
  - Display "Generate Leads" quick action button
  - Load page within 2 seconds
  - _Requirements: 30.1, 30.2, 30.3, 30.4, 30.5, 30.6, 30.7_

### Phase 3: Lead Generation Engine & CRM

- [x] 3.1 Implement lead generation strategy creation
  - Create `generate_lead_strategy()` in LLM service
  - Analyze BusinessProfile to determine required lead fields
  - Define search queries for Google Maps, JustDial, IndiaMART, LinkedIn
  - Define quality validation rules and scoring criteria
  - Define minimum quality threshold
  - Return `LeadGenStrategy` object
  - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_

- [x] 3.2 Build lead generation settings UI
  - Create `LeadGenSettings.tsx` dialog component
  - Display generated strategy in friendly format
  - Add controls: target count (50/100/200), schedule (manual/daily/weekly)
  - Add geographic filters (multi-select), industry filters (inclusions/exclusions)
  - Add minimum score slider (40-100), required fields checkboxes
  - Display cost estimate
  - _Requirements: 9.7, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8, 10.9, 10.10_

- [x] 3.3 Create lead generation API endpoint
  - Implement POST `/api/v1/leads/generate` endpoint
  - Accept LeadGenRequest with business_id and settings
  - Generate or retrieve existing strategy
  - Enqueue scraping task to Celery
  - Return job_id and estimated_cost
  - _Requirements: 10.10, 19.1_

- [x] 3.4 Build base scraper class
  - Create `scrapers/base_scraper.py` abstract class
  - Implement rate limiting (10 requests/min per source)
  - Implement user agent rotation
  - Add `retry_with_backoff()` method
  - Add `normalize_lead()` method for common format
  - _Requirements: 11.4, 11.5, 11.6_

- [x] 3.5 Implement Google Maps scraper
  - Create `scrapers/google_maps_scraper.py` extending BaseScraper
  - Use Playwright with headless Chromium
  - Construct search query from industry and location
  - Scroll results to trigger lazy loading
  - Extract company_name, address, phone, website, rating
  - Click business cards to load detail panels
  - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6, 12.7, 12.8_

- [x] 3.6 Implement JustDial scraper
  - Create `scrapers/justdial_scraper.py` extending BaseScraper
  - Use BeautifulSoup4 for HTML parsing
  - Construct search URL from category and city
  - Extract company_name, phone, address, rating
  - Navigate pagination (up to 10 pages)
  - Handle CAPTCHA gracefully
  - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_

- [x] 3.7 Implement IndiaMART scraper
  - Create `scrapers/indiamart_scraper.py` extending BaseScraper
  - Use BeautifulSoup4 for HTML parsing
  - Search by product/service keywords
  - Extract company_name, contact_person, phone, email, city, categories
  - Increase quality score for GST-verified badges
  - Collect up to 50 leads per query
  - _Requirements: 14.1, 14.2, 14.3, 14.4, 14.5_

- [x] 3.8 Implement LinkedIn scraper
  - Create `scrapers/linkedin_scraper.py` extending BaseScraper
  - Use Playwright with authenticated session
  - Search LinkedIn company pages
  - Extract company_name, employee_count, industry, website, LinkedIn_URL
  - Respect rate limits (5 requests/min)
  - Pause 10 minutes if blocked
  - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5_

- [x] 3.9 Implement lead validation service
  - Create `services/validation_service.py` with validation functions
  - Validate email format using regex and domain checks
  - Block disposable email domains using blocklist
  - Validate phone format (10-digit Indian mobile starting with 6-9)
  - Validate website with HTTP HEAD request (10s timeout)
  - Set validation flags: email_valid, phone_valid, website_active
  - Calculate data_completeness percentage
  - _Requirements: 16.1, 16.2, 16.3, 16.4, 16.5, 16.6, 16.7, 16.8, 16.9_

- [x] 3.10 Write property tests for validation logic
  - **Property 8: Email Format Validation**
  - **Property 9: Indian Phone Number Validation**
  - **Validates: Requirements 16.1, 16.3**
  - Test email and phone validators accept valid formats and reject invalid ones
  - _Requirements: 16.1, 16.3_

- [x] 3.11 Implement lead quality scoring service
  - Create `services/scoring_service.py` with `calculate_lead_score()` function
  - Calculate score 0-100 using weighted formula
  - Data completeness: 25%, target match: 35%, reachability: 25%, recency: 15%
  - Assign lead_tier: "hot" (80+), "warm" (60-79), "cold" (<60)
  - Filter leads below minimum threshold
  - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5, 17.6, 17.7, 17.8, 17.9_

- [x]* 3.12 Write property tests for lead scoring
  - **Property 10: Lead Score Range Constraint**
  - **Property 11: Lead Tier Assignment Consistency**
  - **Validates: Requirements 17.1, 17.6, 17.7, 17.8**
  - Test score always between 0-100 and tier assignment has no gaps/overlaps
  - _Requirements: 17.1, 17.6, 17.7, 17.8_

- [x] 3.13 Implement lead deduplication service
  - Create `utils/fingerprint.py` with fingerprint generation
  - Normalize company_name (lowercase, remove special chars and suffixes)
  - Generate MD5 hash from normalized name + phone
  - Check fingerprint against existing leads in database
  - Return only unique leads
  - _Requirements: 18.1, 18.2, 18.3, 18.4, 11.10, 11.11_

- [x]* 3.14 Write property tests for deduplication
  - **Property 7: Lead Deduplication Within Batch**
  - **Property 12: Fingerprint Generation Consistency**
  - **Property 13: Company Name Normalization Idempotence**
  - **Validates: Requirements 11.10, 18.1, 18.2**
  - Test deduplication removes duplicates, fingerprint is deterministic, normalization is idempotent
  - _Requirements: 11.10, 18.1, 18.2_

- [x] 3.15 Create Celery task for lead scraping
  - Create `tasks/scraping_tasks.py` with `scrape_leads(job_id, strategy)` task
  - Execute scrapers for all sources in parallel
  - Validate each scraped lead
  - Calculate quality score for each lead
  - Deduplicate within batch and against existing CRM
  - Store leads in database with batch tracking
  - Update job progress every 10 seconds via WebSocket
  - _Requirements: 11.1, 11.2, 11.9, 19.6, 19.7_

- [x]* 3.16 Write property test for task retry behavior
  - **Property 14: Task Retry Behavior**
  - **Validates: Requirements 19.10**
  - Test failed tasks retry exactly 2 times with exponential backoff
  - _Requirements: 19.10_

- [x] 3.17 Implement lead storage with batch tracking
  - Insert validated leads into `leads` table
  - Set pipeline_stage to "new"
  - Associate with generation_batch_id
  - Record source field indicating scraper
  - Generate full-text search vector
  - Create record in `lead_generation_batches` table with metrics
  - _Requirements: 18.5, 18.6, 18.7, 18.8, 18.9, 23.1, 23.2, 23.3, 23.4, 23.5, 23.6, 23.7, 23.8_

- [x] 3.18 Build CRM lead list interface
  - Create `app/(dashboard)/leads/page.tsx` with data table
  - Display columns: company, contact, industry, phone, email, score, tier, stage
  - Implement pagination (50 leads per page)
  - Add sortable columns (ascending/descending)
  - Add filters: pipeline_stage, lead_tier, generation_batch_id
  - Add full-text search with debouncing (300ms)
  - Display total and filtered counts
  - Load within 500ms for search queries
  - _Requirements: 20.1, 20.2, 20.3, 20.4, 20.5, 20.6, 20.7, 20.8, 20.9, 20.10_

- [x] 3.19 Build lead detail view
  - Create `app/(dashboard)/leads/[id]/page.tsx` with detail modal
  - Display all lead fields, validation status, score breakdown
  - Show source URL as clickable link
  - Add notes textarea with auto-save
  - Display contact history timeline
  - Add quick action buttons (Email, Call, WhatsApp placeholders)
  - Allow inline editing with save button
  - Add pipeline_stage dropdown
  - _Requirements: 21.1, 21.2, 21.3, 21.4, 21.5, 21.6, 21.7, 21.8, 21.9_

- [x] 3.20 Implement bulk operations
  - Add checkbox selection to lead list
  - Display bulk action bar when leads selected
  - Implement actions: change stage, assign to user, add tag, export CSV
  - Create PATCH `/api/v1/leads/bulk` endpoint
  - Create GET `/api/v1/leads/export` endpoint for CSV generation
  - Limit bulk operations to 100 leads per action
  - _Requirements: 22.1, 22.2, 22.3, 22.4, 22.5, 22.6_

- [x] 3.21 Build lead generation progress UI
  - Create `LeadGenProgress.tsx` component with real-time updates
  - Display progress bar with percentage
  - Show current step messages (e.g., "Scraped 65/100 leads from Google Maps...")
  - Display estimated time remaining
  - Show completion notification with results summary
  - Display error notifications if job fails
  - _Requirements: 8.2, 8.3, 8.4, 8.5, 8.6_

- [x] 3.22 Implement cost tracking
  - Track OpenAI API token usage in LLM service
  - Calculate cost: $0.15/1M input tokens, $0.60/1M output tokens (GPT-4o-mini)
  - Track proxy request count if used
  - Sum costs per lead generation batch
  - Calculate cost per lead
  - Enforce $1.00 budget limit for trial customers
  - Display cost metrics in batch history
  - _Requirements: 24.1, 24.2, 24.3, 24.4, 24.5, 24.6, 24.7, 24.8_

- [x]* 3.23 Write property test for strategy serialization
  - **Property 15: Strategy Serialization Round-Trip**
  - **Validates: Requirements 25.7**
  - Test parsing strategy JSON then serializing produces equivalent object
  - _Requirements: 25.7_

- [x] 3.24 Implement workspace management
  - Create `/api/v1/workspaces` endpoints: GET, POST, GET /:id, POST /:id/invite
  - Implement workspace creation with default workspace on signup
  - Add role-based access control (owner, admin, member, viewer)
  - Create workspace switcher UI in dashboard header
  - Enforce RLS policies in database queries
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

### Phase 4: Deployment & Monitoring

- [x] 4.1 Setup Docker Compose for production
  - Create `docker-compose.prod.yml` with nginx, api, worker, beat, redis services
  - Create `nginx.conf` with reverse proxy, SSL, security headers
  - Create Dockerfile for backend with Poetry
  - Setup volume mounts for Redis persistence
  - Configure health checks for all services
  - _Requirements: 29.1, 29.2, 29.3, 29.4, 29.5_

- [ ] 4.2 Deploy backend to DigitalOcean
  - Provision DigitalOcean Bangalore droplet (2 vCPU, 4GB RAM)
  - Install Docker and Docker Compose
  - Configure environment variables
  - Obtain SSL certificate with Let's Encrypt
  - Run docker-compose up with production config
  - Verify health check endpoints
  - _Requirements: 29.1, 29.2, 29.3, 29.4_

- [ ] 4.3 Deploy frontend to Vercel
  - Connect GitHub repository to Vercel
  - Configure environment variables for API URL and Supabase
  - Deploy to production
  - Verify frontend loads and connects to backend
  - _Requirements: N/A (Deployment)_

- [ ] 4.4 Setup monitoring and alerts
  - Configure UptimeRobot to monitor `/health` endpoint every 5 minutes
  - Setup Sentry for error tracking in backend and frontend
  - Configure Slack webhook for critical alerts
  - Create email alerts for downtime and error spikes
  - Setup Flower UI for Celery job monitoring
  - _Requirements: 26.1, 26.2, 26.3, 26.4, 26.5, 26.6, 26.7_

- [x] 4.5 Implement structured logging
  - Configure JSON logging format for all log entries
  - Log API requests with timestamp, endpoint, user_id, status, response time
  - Log Celery task executions with task_id, status, duration
  - Log scraper attempts with source, query, results, errors
  - Log exceptions with full stack trace
  - Setup log rotation (daily, 30-day retention)
  - _Requirements: 26.1, 26.2, 26.3, 26.4, 26.5, 26.6_

- [ ] 4.6 Checkpoint - System integration testing
  - Test complete user journey: signup → onboard → generate leads → view CRM
  - Test multi-user workspace collaboration
  - Test scheduled lead generation
  - Verify all scrapers working
  - Verify WebSocket real-time updates
  - Load test with 50 concurrent users
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 4.7 Final checkpoint - Production readiness
  - Verify all environment variables configured correctly
  - Verify SSL certificates working
  - Verify database backups configured in Supabase
  - Verify monitoring alerts firing correctly
  - Review security checklist (HTTPS, JWT expiry, RLS, rate limiting, input validation)
  - Monitor logs for 24 hours post-deployment
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional property-based tests and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoint tasks (4.6, 4.7) ensure incremental validation before moving forward
- Property tests validate universal correctness properties from design
- Unit tests and integration tests should be written alongside implementation tasks
- Total property tests: 15 (covering validation, scoring, deduplication, retries, serialization)
- Dependencies flow from Phase 1 → Phase 2 → Phase 3 → Phase 4

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["1.4", "1.6", "1.7"] },
    { "id": 3, "tasks": ["1.5", "1.8"] },
    { "id": 4, "tasks": ["2.1", "2.4"] },
    { "id": 5, "tasks": ["2.2", "2.3", "2.5", "2.6"] },
    { "id": 6, "tasks": ["2.7", "2.9"] },
    { "id": 7, "tasks": ["2.8", "2.10", "2.11"] },
    { "id": 8, "tasks": ["2.12", "2.14"] },
    { "id": 9, "tasks": ["2.13", "2.15"] },
    { "id": 10, "tasks": ["3.1", "3.4"] },
    { "id": 11, "tasks": ["3.2", "3.3", "3.5", "3.6", "3.7", "3.8"] },
    { "id": 12, "tasks": ["3.9", "3.11"] },
    { "id": 13, "tasks": ["3.10", "3.12", "3.13"] },
    { "id": 14, "tasks": ["3.14", "3.15"] },
    { "id": 15, "tasks": ["3.16", "3.17"] },
    { "id": 16, "tasks": ["3.18", "3.19", "3.20"] },
    { "id": 17, "tasks": ["3.21", "3.22", "3.24"] },
    { "id": 18, "tasks": ["3.23"] },
    { "id": 19, "tasks": ["4.1", "4.4", "4.5"] },
    { "id": 20, "tasks": ["4.2", "4.3"] },
    { "id": 21, "tasks": ["4.6"] },
    { "id": 22, "tasks": ["4.7"] }
  ]
}
```
