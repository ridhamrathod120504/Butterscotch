# Requirements Document

## Introduction

This document specifies the requirements for building a complete working MVP of an AI-powered lead generation SaaS platform. The system automates business onboarding, web enrichment, lead generation, and CRM management to replace 4-5 manual workers with full automation.

The MVP consists of three phases:
- **Phase 1:** Foundation (authentication, database, dashboard)
- **Phase 2:** Business Onboarding & Enrichment
- **Phase 3:** Lead Generation Engine & CRM

**Target Success Metrics:**
- User can onboard a business and receive enriched profile in <5 minutes
- User can generate 100 leads in <30 minutes
- Leads have >70 average quality score
- Cost per trial customer <$1.00
- System operates end-to-end without manual intervention

## Glossary

- **System**: The complete AI Lead Gen SaaS platform
- **Auth_Module**: The Supabase-based authentication subsystem
- **Onboarding_Form**: The web form collecting initial business information
- **Enrichment_Engine**: The subsystem that scrapes web sources and enriches business data
- **LLM_Service**: The OpenAI-powered service extracting structured data
- **Lead_Generator**: The subsystem that finds and validates leads
- **Scraper**: Individual web scraping module targeting specific data sources
- **Job_Queue**: The Celery-based background task processor
- **CRM_Interface**: The dashboard for viewing and managing leads
- **WebSocket_Service**: The real-time communication service for progress updates
- **Quality_Scorer**: The component calculating lead quality scores (0-100)
- **Business_Profile**: Structured data representing a customer's business
- **Lead_Record**: Structured data representing a potential customer lead
- **Workspace**: Multi-tenant container isolating data between businesses/agencies
- **User**: Person with authenticated access to the System
- **Trial_Customer**: User in evaluation period with <$1 cost constraint

## Requirements

### Requirement 1: User Authentication

**User Story:** As a user, I want to securely sign up and log in, so that I can access my business data and leads.

#### Acceptance Criteria

1. WHEN a new user provides email and password, THE Auth_Module SHALL create a user account using Supabase Auth
2. WHEN a user provides valid credentials, THE Auth_Module SHALL authenticate the user and issue a JWT token
3. WHEN a JWT token expires after 30 minutes, THE Auth_Module SHALL require re-authentication
4. WHEN a user requests password reset, THE Auth_Module SHALL send a password reset email via Supabase
5. THE Auth_Module SHALL enforce password requirements of minimum 8 characters with at least one uppercase, one lowercase, and one number
6. THE Auth_Module SHALL hash passwords using bcrypt before storage
7. WHEN an authentication request fails 5 times within 15 minutes, THE Auth_Module SHALL temporarily block the IP address for 30 minutes

### Requirement 2: Multi-Tenant Workspace Management

**User Story:** As an agency owner, I want to manage multiple client businesses separately, so that I can provide lead generation services to multiple customers.

#### Acceptance Criteria

1. WHEN a user first authenticates, THE System SHALL create a default workspace for that user
2. THE System SHALL allow a user to create additional workspaces with unique names
3. THE System SHALL enforce row-level security ensuring users access only workspaces where they are members
4. WHEN a user is added to a workspace, THE System SHALL assign a role of owner, admin, member, or viewer
5. WHERE a user has owner role, THE System SHALL allow that user to invite other users to the workspace
6. WHERE a user has viewer role, THE System SHALL restrict that user to read-only access
7. THE System SHALL isolate all business profiles, leads, and settings per workspace

### Requirement 3: Business Onboarding Form

**User Story:** As a business owner, I want to provide my business information through a simple form, so that the system can generate relevant leads for me.

#### Acceptance Criteria

1. THE Onboarding_Form SHALL require business name, industry, target customer description, and offerings description
2. THE Onboarding_Form SHALL accept optional fields including website URL, company size, geographic focus, documents (PDF/DOC/DOCX), and additional context
3. THE Onboarding_Form SHALL validate business name length between 2 and 100 characters
4. THE Onboarding_Form SHALL validate target customer description and offerings description length between 50 and 500 characters
5. THE Onboarding_Form SHALL validate website URL format when provided
6. THE Onboarding_Form SHALL accept up to 5 document files with maximum 10MB per file
7. THE Onboarding_Form SHALL auto-save draft data every 30 seconds to prevent data loss
8. WHEN a user submits the form, THE Onboarding_Form SHALL store data in the businesses table and trigger enrichment
9. THE Onboarding_Form SHALL display character counters for text areas showing remaining characters
10. THE Onboarding_Form SHALL be responsive and functional on mobile devices with viewport width 320px or greater

### Requirement 4: Web Enrichment Service

**User Story:** As a business owner, I want the system to automatically research my business online, so that I don't have to manually enter all details.

#### Acceptance Criteria

1. WHEN a business profile is submitted, THE Enrichment_Engine SHALL scrape the company website if URL is provided
2. WHEN a business profile is submitted, THE Enrichment_Engine SHALL search Google for the company name and industry
3. WHEN a business profile is submitted, THE Enrichment_Engine SHALL attempt to find and scrape the LinkedIn company page
4. THE Enrichment_Engine SHALL attempt to scrape Twitter, Facebook, and Instagram business profiles
5. THE Enrichment_Engine SHALL search for company reviews on Google Business Profile and industry-specific sites
6. THE Enrichment_Engine SHALL search Google News for recent articles about the company
7. WHEN a scraper fails, THE Enrichment_Engine SHALL retry up to 3 times with exponential backoff delays of 5, 15, and 45 seconds
8. IF a scraper fails after 3 retries, THEN THE Enrichment_Engine SHALL log the error and continue with other sources
9. THE Enrichment_Engine SHALL complete all scraping within 5 minutes or proceed with partial data
10. THE Enrichment_Engine SHALL respect robots.txt and implement delays of at least 2 seconds between requests to the same domain
11. THE Enrichment_Engine SHALL rotate user agents across requests to avoid bot detection
12. THE Enrichment_Engine SHALL store raw scraped content in the database for 30 days

### Requirement 5: Document Processing

**User Story:** As a business owner, I want to upload company documents like PDFs and brochures, so that the system understands my business better.

#### Acceptance Criteria

1. WHEN a user uploads a PDF file, THE System SHALL extract text using pdfplumber
2. WHEN a user uploads a DOC or DOCX file, THE System SHALL extract text using python-docx
3. WHEN a user uploads a TXT file, THE System SHALL read the text content directly
4. THE System SHALL preserve document structure including headings and lists during extraction
5. THE System SHALL remove headers, footers, and page numbers from extracted text
6. THE System SHALL store both raw uploaded files and extracted text in the database
7. IF a document extraction fails, THEN THE System SHALL log the error and notify the user via dashboard message

### Requirement 6: LLM Data Extraction

**User Story:** As the system, I want to extract structured business data from scraped content, so that I can generate targeted leads.

#### Acceptance Criteria

1. WHEN enrichment data is collected, THE LLM_Service SHALL aggregate all scraped content and document text
2. THE LLM_Service SHALL use GPT-4o model to extract structured data into defined schema fields
3. THE LLM_Service SHALL extract company_name, industry, sub_industry, company_size, and geographic_focus
4. THE LLM_Service SHALL extract primary_offerings as array, value_proposition as text, and pricing_model as structured object
5. THE LLM_Service SHALL extract customer_type, target_industries, target_demographics, and customer_pain_points
6. THE LLM_Service SHALL extract current_lead_sources, ideal_lead_profile, and monthly_lead_target
7. THE LLM_Service SHALL extract competitors array, unique_selling_points array, and tone_of_voice
8. THE LLM_Service SHALL calculate confidence score (0-100) for each extracted field
9. THE LLM_Service SHALL calculate overall quality_score as weighted average of field confidence and source coverage
10. WHEN a field cannot be extracted from available data, THE LLM_Service SHALL set that field to null
11. THE LLM_Service SHALL complete extraction within 60 seconds or timeout with partial results
12. THE LLM_Service SHALL limit input to 50,000 tokens and summarize if content exceeds limit

### Requirement 7: Follow-up Question System

**User Story:** As a business owner, I want the system to ask clarifying questions when needed, so that I can fill gaps without being overwhelmed.

#### Acceptance Criteria

1. WHEN quality_score is below 75, THE System SHALL trigger follow-up questionnaire
2. WHEN any critical field (company_name, industry, primary_offerings, customer_type, ideal_lead_profile) is null or has confidence below 70, THE System SHALL trigger follow-up questionnaire
3. THE LLM_Service SHALL generate dynamic follow-up form with maximum 10 fields
4. THE System SHALL mark follow-up fields as mandatory when they are critical for lead generation
5. THE System SHALL mark follow-up fields as optional when they improve results but are not critical
6. THE System SHALL allow user to skip optional follow-up fields with warning message about potential lead quality impact
7. THE System SHALL enforce maximum 1 follow-up round per business profile
8. WHEN user submits follow-up responses, THE LLM_Service SHALL re-extract data incorporating new information
9. WHEN user does not complete follow-up within 7 days, THE System SHALL send reminder email
10. WHEN user does not complete follow-up within 14 days, THE System SHALL mark profile as incomplete and allow manual activation

### Requirement 8: Real-Time Progress Updates

**User Story:** As a business owner, I want to see real-time progress while my business is being analyzed, so that I know the system is working.

#### Acceptance Criteria

1. WHEN enrichment starts, THE WebSocket_Service SHALL establish connection with the user's browser
2. WHILE enrichment is in progress, THE WebSocket_Service SHALL send progress updates every 10 seconds
3. THE System SHALL display progress indicator showing estimated time remaining
4. THE System SHALL display status messages indicating current enrichment step (e.g., "Scraping website...", "Analyzing LinkedIn...")
5. WHEN enrichment completes, THE WebSocket_Service SHALL send completion notification with success status
6. IF enrichment fails, THEN THE WebSocket_Service SHALL send error notification with descriptive message
7. THE System SHALL allow user to explore dashboard while enrichment runs in background

### Requirement 9: Lead Generation Strategy

**User Story:** As a business owner, I want the AI to create a custom lead generation strategy for my business, so that I get relevant high-quality leads.

#### Acceptance Criteria

1. WHEN a business profile is complete, THE LLM_Service SHALL analyze the Business_Profile and generate lead generation strategy
2. THE LLM_Service SHALL determine required lead fields based on business type and target customer
3. THE LLM_Service SHALL define search queries for each data source (Google Maps, JustDial, IndiaMART, LinkedIn)
4. THE LLM_Service SHALL define quality validation rules including required fields and scoring criteria
5. THE LLM_Service SHALL define minimum quality threshold (0-100) for lead acceptance
6. THE System SHALL present generated strategy to user in settings dialog before execution
7. WHERE user modifies settings, THE System SHALL update strategy parameters accordingly
8. THE System SHALL store strategy configuration per business profile for reuse

### Requirement 10: Lead Generation Settings

**User Story:** As a business owner, I want to configure how many leads to generate and when, so that I control the lead flow.

#### Acceptance Criteria

1. THE System SHALL allow user to select target lead count from options: 50, 100, or 200
2. THE System SHALL allow user to select schedule type: manual (now), daily, or weekly
3. WHERE schedule type is daily, THE System SHALL allow user to select time of day for generation
4. WHERE schedule type is weekly, THE System SHALL allow user to select day of week and time
5. THE System SHALL allow user to set geographic filters as array of included locations
6. THE System SHALL allow user to set industry filters as arrays of inclusions and exclusions
7. THE System SHALL allow user to set minimum lead score threshold between 40 and 100
8. THE System SHALL allow user to toggle requirements for email, phone, and LinkedIn URL
9. THE System SHALL save settings per business profile
10. WHEN user clicks "Start Generating Leads", THE System SHALL enqueue lead generation job with configured settings

### Requirement 11: Multi-Source Lead Scraping

**User Story:** As the system, I want to scrape leads from multiple Indian data sources in parallel, so that I can generate diverse high-quality leads quickly.

#### Acceptance Criteria

1. WHEN lead generation job starts, THE Lead_Generator SHALL execute scrapers for Google Maps, JustDial, IndiaMART, and LinkedIn in parallel
2. THE Lead_Generator SHALL use Playwright with headless Chromium for JavaScript-heavy sites like Google Maps
3. THE Lead_Generator SHALL use BeautifulSoup4 for static HTML sites like JustDial
4. THE System SHALL implement rate limiting of maximum 10 requests per minute per data source
5. THE System SHALL rotate user agents across requests within each Scraper
6. THE System SHALL implement human-like delays of 1-3 seconds between actions within each Scraper
7. WHEN a Scraper encounters anti-bot detection, THE Scraper SHALL pause for 60 seconds before retrying
8. THE System SHALL set timeout of 30 seconds per page load within scrapers
9. IF a Scraper fails completely, THEN THE Lead_Generator SHALL log error and continue with other scrapers
10. THE Lead_Generator SHALL deduplicate leads within generation batch using company name and phone as fingerprint
11. THE Lead_Generator SHALL deduplicate leads against existing CRM leads using fingerprint matching

### Requirement 12: Google Maps Lead Scraper

**User Story:** As the system, I want to scrape business leads from Google Maps, so that I can find local businesses matching target criteria.

#### Acceptance Criteria

1. THE Google_Maps_Scraper SHALL construct search query from business industry and geographic location
2. THE Google_Maps_Scraper SHALL load Google Maps search results page using Playwright
3. THE Google_Maps_Scraper SHALL scroll results list to trigger lazy loading of additional results
4. THE Google_Maps_Scraper SHALL extract company_name, address, phone, website, and rating from each result
5. THE Google_Maps_Scraper SHALL click on business cards to load detail panels when available
6. THE Google_Maps_Scraper SHALL extract business hours, category, and reviews count from detail panels
7. THE Google_Maps_Scraper SHALL collect leads until target count is reached or no more results available
8. THE Google_Maps_Scraper SHALL handle "no results found" gracefully by returning empty array

### Requirement 13: JustDial Lead Scraper

**User Story:** As the system, I want to scrape business leads from JustDial, so that I can find Indian SMB contacts.

#### Acceptance Criteria

1. THE JustDial_Scraper SHALL construct search URL from business category and city
2. THE JustDial_Scraper SHALL parse search results page HTML using BeautifulSoup4
3. THE JustDial_Scraper SHALL extract company_name, phone numbers, address, and rating from result cards
4. THE JustDial_Scraper SHALL navigate through pagination to collect additional results up to 10 pages
5. THE JustDial_Scraper SHALL handle rate limiting by implementing 3-second delays between page requests
6. IF JustDial returns CAPTCHA, THEN THE JustDial_Scraper SHALL log warning and return collected leads

### Requirement 14: IndiaMART Lead Scraper

**User Story:** As the system, I want to scrape business leads from IndiaMART, so that I can find B2B suppliers and manufacturers.

#### Acceptance Criteria

1. THE IndiaMART_Scraper SHALL construct search query from product/service keywords
2. THE IndiaMART_Scraper SHALL parse supplier listings using BeautifulSoup4
3. THE IndiaMART_Scraper SHALL extract company_name, contact_person, phone, email (if visible), city, and product categories
4. THE IndiaMART_Scraper SHALL handle GST-verified badges by increasing quality score for those leads
5. THE IndiaMART_Scraper SHALL collect up to 50 leads per search query

### Requirement 15: LinkedIn Lead Scraper

**User Story:** As the system, I want to scrape professional leads from LinkedIn, so that I can find B2B contacts and decision-makers.

#### Acceptance Criteria

1. THE LinkedIn_Scraper SHALL search LinkedIn company pages using provided company names
2. THE LinkedIn_Scraper SHALL extract company_name, employee_count, industry, website, and LinkedIn_URL
3. THE LinkedIn_Scraper SHALL respect LinkedIn rate limits of maximum 5 requests per minute
4. IF LinkedIn blocks requests, THEN THE LinkedIn_Scraper SHALL pause for 10 minutes before resuming
5. THE LinkedIn_Scraper SHALL require Playwright with authenticated session for access

### Requirement 16: Lead Data Validation

**User Story:** As the system, I want to validate scraped lead data, so that I only store accurate and reachable contacts.

#### Acceptance Criteria

1. WHEN a lead is scraped, THE System SHALL validate email format using regex pattern for valid email structure
2. THE System SHALL validate email is not from disposable email provider using blocklist of known disposable domains
3. THE System SHALL validate phone number is 10-digit Indian mobile format starting with 6, 7, 8, or 9
4. THE System SHALL validate website URL format and attempt HTTP HEAD request to verify accessibility
5. WHEN website HEAD request succeeds with status 200-299, THE System SHALL mark website_active as true
6. WHEN website HEAD request fails or times out after 10 seconds, THE System SHALL mark website_active as false
7. THE System SHALL set email_valid flag based on format and domain validation results
8. THE System SHALL set phone_valid flag based on format validation results
9. THE System SHALL calculate data_completeness as percentage of non-null fields in Lead_Record

### Requirement 17: Lead Quality Scoring

**User Story:** As the system, I want to score lead quality, so that users get the best leads ranked higher.

#### Acceptance Criteria

1. THE Quality_Scorer SHALL calculate lead score from 0 to 100 using weighted formula
2. THE Quality_Scorer SHALL weight data completeness at 25% of total score
3. THE Quality_Scorer SHALL weight target match at 35% of total score based on industry and location matching
4. THE Quality_Scorer SHALL weight reachability at 25% of total score based on valid email and phone flags
5. THE Quality_Scorer SHALL weight recency at 15% of total score based on data freshness indicators
6. THE Quality_Scorer SHALL assign lead_tier as "hot" when score is 80 or above
7. THE Quality_Scorer SHALL assign lead_tier as "warm" when score is 60 to 79
8. THE Quality_Scorer SHALL assign lead_tier as "cold" when score is below 60
9. THE Quality_Scorer SHALL filter out leads with score below configured minimum threshold before storage

### Requirement 18: Lead Storage and Fingerprinting

**User Story:** As the system, I want to store validated leads without duplicates, so that the CRM contains unique high-quality contacts.

#### Acceptance Criteria

1. WHEN a lead passes validation, THE System SHALL generate fingerprint as MD5 hash of normalized company_name and phone
2. THE System SHALL normalize company_name by converting to lowercase and removing special characters before hashing
3. THE System SHALL check if fingerprint already exists in leads table
4. WHEN fingerprint exists, THE System SHALL skip storing duplicate lead
5. WHEN fingerprint is unique, THE System SHALL insert Lead_Record into leads table
6. THE System SHALL set pipeline_stage to "new" for newly inserted leads
7. THE System SHALL associate lead with generation_batch_id for tracking
8. THE System SHALL record source field indicating which Scraper found the lead
9. THE System SHALL generate full-text search vector from company_name, contact_person, and industry fields

### Requirement 19: Background Job Processing

**User Story:** As the system, I want to process enrichment and lead generation tasks in background, so that the API remains responsive.

#### Acceptance Criteria

1. WHEN enrichment or lead generation is triggered, THE System SHALL enqueue Celery task to Job_Queue
2. THE Job_Queue SHALL use Redis as message broker
3. THE System SHALL run Celery workers with concurrency of 4 on backend server
4. THE System SHALL set task time limit of 3600 seconds (1 hour) maximum
5. THE System SHALL set task soft time limit of 3000 seconds (50 minutes) with warning
6. WHEN a task starts, THE System SHALL update job status to "in_progress" in database
7. WHILE a task executes, THE System SHALL update progress metadata every 10 seconds
8. WHEN a task completes successfully, THE System SHALL update job status to "completed" with results
9. IF a task fails, THEN THE System SHALL update job status to "failed" with error message
10. THE System SHALL retry failed tasks up to 2 times with exponential backoff before final failure
11. THE System SHALL log all task executions with job_id, status, duration, and errors to database

### Requirement 20: CRM Lead List Interface

**User Story:** As a business owner, I want to view all my generated leads in a list, so that I can see my pipeline at a glance.

#### Acceptance Criteria

1. THE CRM_Interface SHALL display leads in table format with columns: company name, contact person, industry, phone, email, score, tier, stage
2. THE CRM_Interface SHALL display 50 leads per page with pagination controls
3. THE CRM_Interface SHALL allow sorting by any column in ascending or descending order
4. THE CRM_Interface SHALL filter leads by pipeline_stage using dropdown menu
5. THE CRM_Interface SHALL filter leads by lead_tier using checkbox group (hot, warm, cold)
6. THE CRM_Interface SHALL filter leads by generation_batch_id using dropdown of batch dates
7. THE CRM_Interface SHALL provide full-text search input that searches across company_name, contact_person, and industry
8. WHEN search query is entered, THE CRM_Interface SHALL return results within 500 milliseconds
9. THE CRM_Interface SHALL display total lead count and filtered count
10. THE CRM_Interface SHALL be responsive and functional on mobile devices with viewport width 768px or greater

### Requirement 21: CRM Lead Detail View

**User Story:** As a business owner, I want to view detailed information about a lead, so that I can decide how to reach out.

#### Acceptance Criteria

1. WHEN a user clicks on a lead in list, THE CRM_Interface SHALL display detailed view in modal or side panel
2. THE CRM_Interface SHALL display all lead fields including company info, contact details, validation status, and score breakdown
3. THE CRM_Interface SHALL display source URL as clickable link opening in new tab
4. THE CRM_Interface SHALL display notes textarea allowing user to add and edit notes
5. THE CRM_Interface SHALL display contact history showing timestamps and methods of previous contacts
6. THE CRM_Interface SHALL allow user to edit lead fields inline with save button
7. WHEN user saves edits, THE System SHALL validate changes and update leads table
8. THE CRM_Interface SHALL display quick action buttons for Email, Call, and WhatsApp (placeholder buttons for future)
9. THE CRM_Interface SHALL allow user to change pipeline_stage via dropdown

### Requirement 22: CRM Bulk Operations

**User Story:** As a business owner, I want to perform actions on multiple leads at once, so that I can manage my pipeline efficiently.

#### Acceptance Criteria

1. THE CRM_Interface SHALL allow user to select multiple leads using checkboxes
2. THE CRM_Interface SHALL display bulk action bar when one or more leads are selected
3. THE CRM_Interface SHALL provide bulk actions: change stage, assign to user, add tag, export CSV
4. WHEN user selects "Change Stage" bulk action, THE System SHALL update pipeline_stage for all selected leads
5. WHEN user selects "Export CSV" bulk action, THE System SHALL generate CSV file with all selected lead data and trigger browser download
6. THE System SHALL limit bulk operations to 100 leads per action to prevent timeout

### Requirement 23: Lead Generation Batch Tracking

**User Story:** As a business owner, I want to see metrics for each lead generation run, so that I can evaluate performance.

#### Acceptance Criteria

1. WHEN lead generation job completes, THE System SHALL create record in lead_generation_batches table
2. THE System SHALL record total_leads_found as count of scraped leads before filtering
3. THE System SHALL record total_leads_valid as count of leads passing validation
4. THE System SHALL record total_leads_stored as count of unique leads inserted into CRM
5. THE System SHALL record average_lead_score as mean of all stored lead scores
6. THE System SHALL record started_at and completed_at timestamps
7. THE System SHALL record duration_seconds as difference between timestamps
8. THE System SHALL record errors as JSON array of error messages from failed scrapers
9. THE CRM_Interface SHALL display batch history with key metrics in dashboard

### Requirement 24: Cost Tracking

**User Story:** As the system, I want to track costs per lead generation job, so that we stay within budget constraints.

#### Acceptance Criteria

1. THE System SHALL track OpenAI API token usage for each LLM_Service call
2. THE System SHALL calculate OpenAI cost using rate of $0.005 per 1K tokens for GPT-4o
3. WHEN proxy services are used, THE System SHALL track proxy request count and calculate cost
4. THE System SHALL sum all costs for a lead generation batch and store in cost_usd field
5. THE System SHALL calculate cost per lead as cost_usd divided by total_leads_stored
6. WHERE user is Trial_Customer, THE System SHALL enforce maximum budget of $1.00 per batch
7. WHEN budget would be exceeded, THE System SHALL stop execution and notify user via WebSocket and email
8. THE CRM_Interface SHALL display cost metrics in batch history

### Requirement 25: Parser for Lead Generation Strategy

**User Story:** As the system, I want to parse LLM-generated lead generation strategies, so that I can configure scrapers correctly.

#### Acceptance Criteria

1. WHEN LLM_Service generates strategy, THE System SHALL parse strategy JSON into validated Python objects
2. THE System SHALL validate strategy contains search_queries array with entries for each enabled data source
3. THE System SHALL validate strategy contains lead_schema object defining required and optional fields
4. THE System SHALL validate strategy contains quality_rules object with validation logic and minimum_score
5. IF strategy parsing fails, THEN THE System SHALL log error and use default strategy template
6. THE System SHALL create a pretty-printer function that formats strategy back to human-readable JSON
7. FOR ALL valid strategy objects, THE System SHALL verify parsing then pretty-printing then parsing produces equivalent object (round-trip property)

### Requirement 26: Error Handling and Logging

**User Story:** As a developer, I want comprehensive error logging, so that I can debug issues quickly.

#### Acceptance Criteria

1. THE System SHALL log all API requests with timestamp, endpoint, user_id, status code, and response time
2. THE System SHALL log all Celery task executions with task_id, arguments, status, and duration
3. THE System SHALL log all scraper attempts with source, query, results count, and errors
4. WHEN any exception occurs, THE System SHALL log full stack trace with contextual metadata
5. THE System SHALL use structured logging format (JSON) for all log entries
6. THE System SHALL rotate log files daily and retain logs for 30 days
7. THE System SHALL send critical error alerts to configured email or Slack webhook within 5 minutes

### Requirement 27: API Rate Limiting

**User Story:** As the system, I want to enforce API rate limits, so that I prevent abuse and ensure fair usage.

#### Acceptance Criteria

1. THE System SHALL limit each user to 100 API requests per minute
2. THE System SHALL limit each workspace to 1000 API requests per minute
3. WHEN rate limit is exceeded, THE System SHALL return HTTP 429 status code with Retry-After header
4. THE System SHALL use Redis for tracking request counts per user and workspace
5. THE System SHALL reset rate limit counters every minute using sliding window algorithm

### Requirement 28: Database Backup and Recovery

**User Story:** As the system administrator, I want automated database backups, so that data is protected against loss.

#### Acceptance Criteria

1. THE System SHALL leverage Supabase automatic daily backups for free tier
2. WHEN database corruption is detected, THE System SHALL alert administrator via email within 10 minutes
3. THE System SHALL provide documentation for restoring from Supabase backup in under 1 hour

### Requirement 29: Health Check and Monitoring

**User Story:** As the system administrator, I want health check endpoints, so that I can monitor system status.

#### Acceptance Criteria

1. THE System SHALL expose /health endpoint returning status 200 when API is responsive
2. THE System SHALL expose /health/db endpoint checking Supabase connection and returning status 200 when connected
3. THE System SHALL expose /health/redis endpoint checking Redis connection and returning status 200 when connected
4. THE System SHALL expose /health/workers endpoint checking if at least one Celery worker is active
5. WHEN any health check fails, THE System SHALL return HTTP 503 status code with error details

### Requirement 30: System Dashboard

**User Story:** As a business owner, I want to see an overview dashboard after login, so that I understand my current status.

#### Acceptance Criteria

1. THE CRM_Interface SHALL display dashboard as default landing page after authentication
2. THE Dashboard SHALL display count of total leads, new leads, and leads by tier (hot, warm, cold)
3. THE Dashboard SHALL display list of recent lead generation batches with status and results
4. THE Dashboard SHALL display business profile completion status with link to edit if incomplete
5. WHEN enrichment is in progress, THE Dashboard SHALL display progress indicator with estimated time remaining
6. THE Dashboard SHALL display quick action button "Generate Leads" opening settings dialog
7. THE Dashboard SHALL load within 2 seconds on broadband connection

