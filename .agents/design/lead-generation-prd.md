# Product Requirements Document: Lead Generation Engine & CRM

**Version:** 1.0  
**Status:** FINALIZED  
**Last Updated:** 2026-12-13  
**Owner:** Product Team  

---

## 1. Executive Summary

### 1.1 Problem Statement
After capturing business information in Step 1, the system must automatically generate high-quality, targeted leads and store them in a CRM for outreach. This is the core value proposition of the platform.

### 1.2 Solution Overview
An intelligent lead generation engine that:
- Uses LLM to analyze business profile and create custom lead generation strategies
- Scrapes multiple Indian data sources (Google Maps, JustDial, IndiaMART, LinkedIn, etc.)
- Validates and scores lead quality automatically
- Stores leads in an organized CRM with pipeline management
- Operates within $0.50-1.00 per trial customer budget

### 1.3 Success Metrics
- **Lead quality score:** >75% of leads scored 60+ (qualified)
- **Lead generation time:** <30 minutes to generate 100 leads
- **Accuracy rate:** >90% valid contact information (verified emails/phones)
- **Cost per lead:** <$0.01 for trial customers
- **User satisfaction:** >80% say "leads match my target customer"
- **Conversion rate:** >20% of trial users convert to paid (indicates lead quality)

---

## 2. Core Architecture

### 2.1 System Flow

```
┌─────────────────────────────────────────────────────────────┐
│  STEP 1: Business Profile Complete                          │
│  (from onboarding - has all business context)               │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2A: LLM Strategy Generation                           │
│  - Analyze business profile                                 │
│  - Determine target lead characteristics                    │
│  - Generate search strategies per data source               │
│  - Define lead schema (required/optional fields)            │
│  - Create quality validation rules                          │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2B: User Review & Settings                            │
│  - Show generated strategy in popup                         │
│  - User configures: quantity, schedule, filters             │
│  - User approves or tweaks settings                         │
│  - Click "Start Generating Leads"                           │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2C: Parallel Lead Scraping (Background Job)           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Google Maps  │  │  JustDial    │  │  IndiaMART   │     │
│  │  Scraper     │  │  Scraper     │  │  Scraper     │ ... │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         └──────────────────┴─────────────────┘             │
│                            ↓                                │
│               Raw Lead Data (deduplicate)                   │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2D: Lead Enrichment & Validation                      │
│  - Parse and structure lead data                            │
│  - Validate emails (format, disposable check)               │
│  - Validate phones (Indian mobile format)                   │
│  - Check website accessibility                              │
│  - Calculate lead quality score                             │
│  - Filter out low-quality (<40 score)                       │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2E: Store in CRM                                      │
│  - Save leads to database                                   │
│  - Organize by generation batch                             │
│  - Assign to pipeline stage: "New"                          │
│  - Trigger notification to user                             │
└────────────────────┬────────────────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────────────────┐
│  STEP 2F: User Views Leads in CRM                           │
│  - Browse/search/filter leads                               │
│  - View lead details                                        │
│  - Edit/enrich individual leads                             │
│  - Export leads                                             │
│  - Ready for Step 3 (Outreach)                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Component 1: LLM Strategy Generation

### 3.1 Input Data (From Step 1)

**Business Profile Schema:**
```json
{
  "company_name": "Acme Digital Marketing",
  "industry": "Marketing Agency",
  "sub_industry": "Digital Marketing",
  "company_size": "11-50",
  "geographic_focus": ["Maharashtra", "Delhi", "Bangalore"],
  
  "primary_offerings": [
    "Social media management",
    "SEO services",
    "Paid advertising"
  ],
  "value_proposition": "Affordable digital marketing for small businesses",
  "pricing_model": {
    "type": "B2B",
    "model": "subscription",
    "price_range": "₹15,000-50,000/month"
  },
  
  "customer_type": "B2B",
  "target_industries": ["E-commerce", "Retail", "Food & Beverage"],
  "customer_pain_points": [
    "No online presence",
    "Low social media engagement",
    "No marketing expertise"
  ],
  "ideal_lead_profile": "Small e-commerce businesses with 5-20 employees, annual revenue 50L-5Cr, struggling with online visibility",
  "monthly_lead_target": 100
}
```

### 3.2 LLM Prompt Template

**System Role:**
```
You are an expert lead generation strategist specializing in the Indian market. 
Your job is to analyze a business profile and create an intelligent, targeted 
lead generation plan that finds the right prospects efficiently.
```

**User Prompt:**
```
BUSINESS PROFILE:
{business_profile_json}

YOUR TASK:
Generate a comprehensive lead generation strategy that will find high-quality 
leads matching this business's ideal customer profile.

OUTPUT REQUIREMENTS:

1. LEAD CHARACTERISTICS (What defines a good lead for this business?)
{
  "ideal_lead": {
    "company_type": "...",
    "company_size": "...",
    "industries": ["..."],
    "geographic_locations": ["..."],
    "decision_maker_titles": ["Founder", "CEO", "Marketing Manager"],
    "signals_of_need": ["Has website but low traffic", "Active on social media", ...]
  }
}

2. DATA SOURCES (Prioritized list - which sources to scrape)
{
  "sources": [
    {
      "name": "google_maps",
      "priority": 1,
      "reason": "Find local businesses with physical presence",
      "search_queries": [
        "online clothing store Mumbai",
        "e-commerce business Andheri",
        ...
      ],
      "filters": {
        "business_status": "OPERATIONAL",
        "rating": ">3.5"
      },
      "expected_leads": 60
    },
    {
      "name": "justdial",
      "priority": 2,
      "reason": "Indian SMB directory with contact details",
      "search_params": {
        "category": "E-Commerce",
        "location": ["Mumbai", "Delhi", "Bangalore"]
      },
      "expected_leads": 30
    },
    ...
  ]
}

3. LEAD SCHEMA (What data points to collect per lead)
{
  "required_fields": [
    "company_name",
    "contact_person_name",
    "phone",
    "email"
  ],
  "optional_fields": [
    "website",
    "linkedin_url",
    "facebook_url",
    "instagram_handle",
    "company_size_estimate",
    "annual_revenue_estimate"
  ],
  "computed_fields": [
    "lead_score",
    "data_completeness",
    "reachability_score"
  ]
}

4. QUALITY VALIDATION RULES
{
  "validation_rules": [
    {
      "field": "email",
      "rules": [
        "Must be valid email format",
        "Prefer business domain over free email (gmail/yahoo)",
        "Not from disposable email providers"
      ]
    },
    {
      "field": "phone",
      "rules": [
        "Must be 10-digit Indian mobile",
        "Starts with 6, 7, 8, or 9",
        "Not a landline"
      ]
    },
    {
      "field": "company_size",
      "rules": [
        "Must be within range: 5-50 employees",
        "If not found, estimate from LinkedIn/website"
      ]
    }
  ],
  
  "scoring_criteria": {
    "data_completeness": {
      "weight": 0.25,
      "calculation": "(filled_required_fields + filled_optional_fields) / total_fields * 100"
    },
    "target_match": {
      "weight": 0.35,
      "calculation": "How well does lead match ideal_lead_profile?"
    },
    "reachability": {
      "weight": 0.25,
      "calculation": "Has valid email (10pts) + valid phone (10pts) + verified (5pts)"
    },
    "recency": {
      "weight": 0.15,
      "calculation": "Business active in last 6 months? Social media posts?"
    }
  },
  
  "thresholds": {
    "hot_lead": 80,
    "warm_lead": 60,
    "cold_lead": 40,
    "discard": 40
  }
}

5. EXECUTION ESTIMATE
{
  "total_expected_leads": 105,
  "execution_time_minutes": 25,
  "estimated_cost": "$0.80",
  "breakdown": {
    "google_maps": {"leads": 60, "time": 12, "cost": "$0.40"},
    "justdial": {"leads": 30, "time": 8, "cost": "$0.25"},
    "linkedin": {"leads": 15, "time": 5, "cost": "$0.15"}
  }
}

CONSTRAINTS:
- Focus on Indian market data sources
- Keep cost under $1 per customer
- Prioritize quality over quantity
- Use free/low-cost scraping where possible
- All contact info must be valid and reachable

OUTPUT FORMAT: Valid JSON only, no explanations outside JSON.
```

### 3.3 LLM Output Processing

**Strategy Validation:**
```python
def validate_strategy(strategy_json):
    """Ensure LLM output is usable"""
    
    required_keys = [
        'ideal_lead',
        'sources',
        'required_fields',
        'validation_rules',
        'scoring_criteria'
    ]
    
    # Check all keys present
    for key in required_keys:
        if key not in strategy_json:
            raise ValidationError(f"Missing required key: {key}")
    
    # Validate sources have scraper implementations
    supported_sources = [
        'google_maps', 'justdial', 'indiamart', 
        'linkedin', 'facebook', 'tradeindia'
    ]
    
    for source in strategy_json['sources']:
        if source['name'] not in supported_sources:
            # Flag unsupported source, skip it
            log_warning(f"Unsupported source: {source['name']}")
    
    # Ensure cost is within budget
    if strategy_json['execution_estimate']['estimated_cost'] > 1.0:
        # Ask LLM to optimize
        strategy_json = optimize_for_cost(strategy_json)
    
    return strategy_json
```

---

## 4. Component 2: User Settings & Approval

### 4.1 Settings Popup UI

**Modal Dialog (shown after onboarding or on "Generate Leads" button):**

```
┌──────────────────────────────────────────────────────────┐
│  🎯 Lead Generation Settings                              │
│                                                           │
│  Based on your business profile, here's our plan:        │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  📊 Target Profile                                        │
│  ┌────────────────────────────────────────────────────┐  │
│  │ • E-commerce businesses                            │  │
│  │ • 5-20 employees                                   │  │
│  │ • Located in: Mumbai, Delhi, Bangalore            │  │
│  │ • Industries: Retail, Fashion, Electronics        │  │
│  └────────────────────────────────────────────────────┘  │
│                                                           │
│  🔍 Search Strategy                                       │
│  ┌────────────────────────────────────────────────────┐  │
│  │ ✓ Google Maps         (~60 leads, 12 mins)       │  │
│  │ ✓ JustDial            (~30 leads, 8 mins)        │  │
│  │ ✓ IndiaMART           (~15 leads, 5 mins)        │  │
│  │                                                    │  │
│  │ Total: ~105 leads in 25 minutes                   │  │
│  └────────────────────────────────────────────────────┘  │
│                                                           │
│  ⚙️ Your Preferences                                      │
│                                                           │
│  Lead Quantity Target                                     │
│  ○ 50 leads   ◉ 100 leads   ○ 200 leads   ○ Custom: [_] │
│                                                           │
│  Scheduling                                               │
│  ◉ Generate now (one-time)                               │
│  ○ Daily at [09:00] AM                                   │
│  ○ Weekly on [Monday ▼] at [09:00] AM                   │
│  ○ Manual trigger only                                   │
│                                                           │
│  Geographic Filters                                       │
│  [x] Maharashtra  [x] Delhi  [x] Karnataka  [ ] All India│
│                                                           │
│  Quality Settings                                         │
│  Minimum lead score:  [60] ━━━━━●━━━ 100                │
│  (Higher = fewer but better quality leads)               │
│                                                           │
│  ☑ Require email address                                 │
│  ☑ Require phone number                                  │
│  ☐ Require LinkedIn profile                              │
│  ☑ Exclude duplicate leads                               │
│                                                           │
│  🎛️ Advanced (Optional - Click to expand)                │
│  [+] Exclude specific companies or industries            │
│                                                           │
│  💰 Estimated Cost: $0.80 for this batch                 │
│                                                           │
│  ┌────────────────────────────────────────────────────┐  │
│  │ ⚡ Free Trial: First 100 leads free!               │  │
│  │    After that: $0.01 per lead or $50/month unlimited│ │
│  └────────────────────────────────────────────────────┘  │
│                                                           │
│  [« Back]              [Save for Later]  [Start Now →]   │
└──────────────────────────────────────────────────────────┘
```

### 4.2 Settings Schema

**Database Storage:**
```sql
CREATE TABLE lead_generation_settings (
  id UUID PRIMARY KEY,
  business_id UUID REFERENCES businesses(id),
  
  -- Quantity
  target_lead_count INTEGER DEFAULT 100,
  
  -- Scheduling
  schedule_type ENUM('manual', 'one_time', 'daily', 'weekly') DEFAULT 'one_time',
  schedule_time TIME,
  schedule_day VARCHAR(20), -- for weekly: "Monday", "Tuesday", etc.
  next_run_at TIMESTAMP,
  
  -- Filters
  geographic_filters JSONB, -- ["Maharashtra", "Delhi"]
  industry_inclusions JSONB, -- ["Retail", "E-commerce"]
  industry_exclusions JSONB, -- ["Healthcare", "Legal"]
  company_exclusions JSONB, -- ["CompanyName1", "CompanyName2"]
  
  -- Quality
  minimum_lead_score INTEGER DEFAULT 60,
  require_email BOOLEAN DEFAULT TRUE,
  require_phone BOOLEAN DEFAULT TRUE,
  require_linkedin BOOLEAN DEFAULT FALSE,
  exclude_duplicates BOOLEAN DEFAULT TRUE,
  
  -- LLM-generated strategy (stored for reference)
  generated_strategy JSONB,
  
  -- Metadata
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);
```

### 4.3 User Actions

**Save for Later:**
- Store settings in database
- Don't trigger execution
- User can modify and start later

**Start Now:**
- Validate settings (required fields filled)
- Create lead generation job in queue
- Redirect to CRM with "Generation in progress..." message
- Send notification when complete

---

## 5. Component 3: Multi-Source Scraper Architecture

### 5.1 Scraper Modules (Individual per source)

**Directory Structure:**
```
scrapers/
├── __init__.py
├── base_scraper.py          # Abstract base class
├── google_maps_scraper.py   # Google Maps/Business
├── justdial_scraper.py      # JustDial
├── indiamart_scraper.py     # IndiaMART
├── tradeindia_scraper.py    # TradeIndia
├── linkedin_scraper.py      # LinkedIn (careful - rate limited)
├── facebook_scraper.py      # Facebook business pages
├── sulekha_scraper.py       # Sulekha
└── utils/
    ├── proxy_manager.py     # Proxy rotation
    ├── rate_limiter.py      # Respect rate limits
    └── captcha_handler.py   # CAPTCHA solving (if needed)
```

### 5.2 Base Scraper Interface

```python
# scrapers/base_scraper.py

from abc import ABC, abstractmethod
from typing import List, Dict, Optional

class BaseScraper(ABC):
    """
    Abstract base class for all scrapers.
    Each scraper implements search() method.
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.rate_limiter = RateLimiter(
            requests_per_minute=config.get('rpm', 10)
        )
        self.proxy_manager = ProxyManager() if config.get('use_proxy') else None
    
    @abstractmethod
    async def search(self, query: Dict) -> List[Dict]:
        """
        Execute search and return raw lead data.
        
        Args:
            query: Search parameters from LLM strategy
                   e.g., {"search_term": "ecommerce store", "location": "Mumbai"}
        
        Returns:
            List of raw lead dictionaries
            [
                {
                    "company_name": "ABC Store",
                    "phone": "+91-9876543210",
                    "email": "contact@abcstore.com",
                    "website": "https://abcstore.com",
                    "address": "Andheri, Mumbai",
                    "source": "google_maps",
                    "source_url": "https://maps.google.com/...",
                    "scraped_at": "2026-12-13T10:30:00Z"
                },
                ...
            ]
        """
        pass
    
    @abstractmethod
    def validate_config(self, query: Dict) -> bool:
        """Validate that query params are correct for this scraper"""
        pass
    
    async def _make_request(self, url: str, **kwargs) -> str:
        """
        Common request handler with rate limiting and proxy support
        """
        await self.rate_limiter.wait()
        
        if self.proxy_manager:
            proxy = self.proxy_manager.get_next_proxy()
            kwargs['proxy'] = proxy
        
        # Use httpx or aiohttp for async requests
        response = await httpx.get(url, **kwargs)
        return response.text
    
    def _parse_html(self, html: str, selectors: Dict) -> Dict:
        """
        Common HTML parsing logic using BeautifulSoup
        """
        soup = BeautifulSoup(html, 'html.parser')
        result = {}
        
        for field, selector in selectors.items():
            element = soup.select_one(selector)
            result[field] = element.text.strip() if element else None
        
        return result
```

### 5.3 Example: Google Maps Scraper

```python
# scrapers/google_maps_scraper.py

import asyncio
from playwright.async_api import async_playwright
from .base_scraper import BaseScraper

class GoogleMapsScraper(BaseScraper):
    """
    Scrapes Google Maps/Business listings.
    
    Strategy:
    - Use Playwright (headless browser) for JS-rendered content
    - Slow scrolling to avoid detection
    - Extract: name, phone, website, address, rating, reviews
    """
    
    SOURCE_NAME = "google_maps"
    
    def validate_config(self, query: Dict) -> bool:
        required = ['search_term', 'location']
        return all(key in query for key in required)
    
    async def search(self, query: Dict) -> List[Dict]:
        """
        Query format:
        {
            "search_term": "e-commerce store",
            "location": "Mumbai",
            "max_results": 60
        }
        """
        if not self.validate_config(query):
            raise ValueError("Invalid query for Google Maps scraper")
        
        search_term = query['search_term']
        location = query['location']
        max_results = query.get('max_results', 50)
        
        leads = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            # Construct Google Maps search URL
            search_url = (
                f"https://www.google.com/maps/search/"
                f"{search_term}+{location}/@"
            )
            
            await page.goto(search_url)
            await page.wait_for_selector('[role="article"]', timeout=10000)
            
            # Scroll to load more results
            results_panel = await page.query_selector('[role="feed"]')
            
            for _ in range(10):  # Scroll 10 times
                await results_panel.evaluate('el => el.scrollBy(0, 1000)')
                await asyncio.sleep(2)  # Slow scroll, avoid detection
            
            # Extract business listings
            articles = await page.query_selector_all('[role="article"]')
            
            for article in articles[:max_results]:
                try:
                    lead = await self._extract_lead_from_article(article)
                    if lead:
                        leads.append(lead)
                except Exception as e:
                    print(f"Error extracting lead: {e}")
                    continue
            
            await browser.close()
        
        return leads
    
    async def _extract_lead_from_article(self, article) -> Optional[Dict]:
        """Extract lead data from a single Google Maps listing"""
        
        try:
            # Click to open details panel
            await article.click()
            await asyncio.sleep(1)
            
            # Extract data (selectors may need updating if Google changes HTML)
            company_name = await article.query_selector('[class*="fontHeadline"]')
            company_name = await company_name.inner_text() if company_name else None
            
            # Phone number
            phone_button = await article.query_selector('[aria-label*="Phone"]')
            phone = await phone_button.get_attribute('aria-label') if phone_button else None
            if phone:
                phone = phone.replace('Phone: ', '').strip()
            
            # Website
            website_button = await article.query_selector('[aria-label*="Website"]')
            website = await website_button.get_attribute('href') if website_button else None
            
            # Address
            address_elem = await article.query_selector('[class*="fontBodyMedium"]')
            address = await address_elem.inner_text() if address_elem else None
            
            # Rating
            rating_elem = await article.query_selector('[role="img"][aria-label*="stars"]')
            rating = await rating_elem.get_attribute('aria-label') if rating_elem else None
            
            if not company_name:
                return None
            
            return {
                "company_name": company_name,
                "phone": phone,
                "website": website,
                "address": address,
                "rating": rating,
                "source": self.SOURCE_NAME,
                "source_url": await article.page.url,
                "scraped_at": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            print(f"Failed to extract lead: {e}")
            return None
```

### 5.4 Cost Optimization Strategies

**Free Tier Scraping (Target: $0-0.50 per customer):**

1. **Use Residential IP (Indian VPS)**
   - Rent cheap Indian VPS: DigitalOcean Bangalore ($6/month)
   - Looks like local traffic, less likely to be blocked
   - Share across multiple customers: $6/month ÷ 100 customers = $0.06/customer

2. **Slow Rate Limiting**
   - 1 request every 3-5 seconds
   - Mimics human browsing behavior
   - Avoids rate limit triggers

3. **Free Proxies for Non-Critical Sources**
   - Use free proxy lists for low-priority sources
   - Rotate through 10-20 free proxies
   - Accept 50% failure rate (supplement with direct requests)

4. **Playwright Browser Pooling**
   - Reuse browser instances across jobs
   - Launch once, keep alive for 1 hour
   - Reduces overhead: 5x faster

5. **Cache Aggressively**
   - Store raw scraped HTML for 7 days
   - If user regenerates leads, re-parse cached data (free)
   - Only re-scrape if >7 days old

**Paid Tier Scraping (For paid customers: $0.50-1.00 budget):**

1. **Residential Proxy Service**
   - Bright Data India proxies: $5 per GB
   - 1GB ≈ 10,000 requests
   - $0.0005 per request = $0.50 per 1000 leads

2. **CAPTCHA Solving (if needed)**
   - 2Captcha: $1 per 1000 solves
   - Only use for high-value sources (LinkedIn)
   - Budget: $0.10 per customer

3. **Third-Party APIs (Fallback)**
   - Hunter.io: $0.10 per email verification
   - Use only for final validation, not bulk scraping
   - Budget: $0.20 per customer (verify top 20 leads)

**Total Cost Breakdown (Trial Customer):**
```
VPS (shared):              $0.06
LLM calls (GPT-4o-mini):   $0.03
Proxies (if needed):       $0.20
CAPTCHA (if needed):       $0.10
Email validation:          $0.15
Buffer:                    $0.46
─────────────────────────────
TOTAL:                     $1.00
```

---

## 6. Component 4: Lead Validation & Scoring

### 6.1 Validation Pipeline

**After scraping, before storing in CRM:**

```python
async def validate_and_score_lead(raw_lead: Dict, strategy: Dict) -> Optional[Dict]:
    """
    Validates raw scraped lead and assigns quality score.
    Returns enriched lead or None if invalid.
    """
    
    # Step 1: Basic validation (required fields)
    if not raw_lead.get('company_name'):
        return None  # Company name is mandatory
    
    validation_rules = strategy['validation_rules']
    
    # Step 2: Email validation
    email = raw_lead.get('email')
    if email:
        email_score = validate_email(email, validation_rules['email'])
    else:
        email_score = 0
    
    # Step 3: Phone validation
    phone = raw_lead.get('phone')
    if phone:
        phone_score = validate_phone(phone, validation_rules['phone'])
    else:
        phone_score = 0
    
    # Step 4: Website validation
    website = raw_lead.get('website')
    if website:
        website_score = await validate_website(website)
    else:
        website_score = 0
    
    # Step 5: Calculate completeness
    required_fields = strategy['required_fields']
    optional_fields = strategy['optional_fields']
    
    completeness_score = calculate_completeness(
        raw_lead, required_fields, optional_fields
    )
    
    # Step 6: Calculate quality score
    scoring_criteria = strategy['scoring_criteria']
    
    quality_score = (
        completeness_score * scoring_criteria['data_completeness']['weight'] +
        (email_score + phone_score) / 2 * scoring_criteria['reachability']['weight'] +
        # target_match and recency calculated separately
        50 * scoring_criteria['target_match']['weight'] +  # Default 50 for now
        50 * scoring_criteria['recency']['weight']
    )
    
    # Step 7: Filter by minimum threshold
    min_score = strategy['thresholds']['discard']
    if quality_score < min_score:
        return None  # Discard low-quality lead
    
    # Step 8: Enrich lead with metadata
    enriched_lead = {
        **raw_lead,
        "lead_score": round(quality_score),
        "lead_tier": categorize_lead(quality_score, strategy['thresholds']),
        "data_completeness": completeness_score,
        "email_valid": email_score > 0,
        "phone_valid": phone_score > 0,
        "website_active": website_score > 0,
        "validated_at": datetime.utcnow().isoformat()
    }
    
    return enriched_lead


def validate_email(email: str, rules: List[str]) -> int:
    """
    Validates email and returns score (0-10).
    """
    score = 0
    
    # Basic format check
    if not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
        return 0
    
    score += 3  # Valid format
    
    # Check if disposable
    disposable_domains = [
        'tempmail.com', 'guerrillamail.com', '10minutemail.com',
        'mailinator.com', 'throwaway.email'
    ]
    domain = email.split('@')[1]
    if domain in disposable_domains:
        return 0  # Reject disposable
    
    score += 2  # Not disposable
    
    # Prefer business domain over free email
    free_domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com']
    if domain not in free_domains:
        score += 5  # Business email (bonus)
    else:
        score += 2  # Free email (acceptable)
    
    return min(score, 10)


def validate_phone(phone: str, rules: List[str]) -> int:
    """
    Validates Indian phone number and returns score (0-10).
    """
    # Clean phone number
    cleaned = re.sub(r'[^\d]', '', phone)
    
    # Remove country code if present
    if cleaned.startswith('91') and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith('0') and len(cleaned) == 11:
        cleaned = cleaned[1:]
    
    # Check format: 10 digits, starts with 6-9
    if len(cleaned) == 10 and cleaned[0] in '6789':
        return 10  # Valid Indian mobile
    
    return 0  # Invalid


async def validate_website(url: str) -> int:
    """
    Checks if website is accessible and returns score (0-10).
    """
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(url, follow_redirects=True)
            
            if response.status_code == 200:
                # Check if parked domain (common indicators)
                html = response.text.lower()
                parked_indicators = [
                    'this domain is for sale',
                    'domain parked',
                    'coming soon',
                    'under construction'
                ]
                
                if any(indicator in html for indicator in parked_indicators):
                    return 3  # Parked domain (low score)
                
                return 10  # Active website
            
            return 5  # Accessible but non-200 status
    
    except Exception:
        return 0  # Unreachable


def calculate_completeness(lead: Dict, required: List[str], optional: List[str]) -> int:
    """
    Calculates data completeness score (0-100).
    """
    total_fields = len(required) + len(optional)
    filled_required = sum(1 for field in required if lead.get(field))
    filled_optional = sum(1 for field in optional if lead.get(field))
    
    # Required fields are weighted 2x
    weighted_filled = (filled_required * 2) + filled_optional
    weighted_total = (len(required) * 2) + len(optional)
    
    return int((weighted_filled / weighted_total) * 100)


def categorize_lead(score: int, thresholds: Dict) -> str:
    """
    Categorizes lead as hot/warm/cold based on score.
    """
    if score >= thresholds['hot_lead']:
        return 'hot'
    elif score >= thresholds['warm_lead']:
        return 'warm'
    elif score >= thresholds['cold_lead']:
        return 'cold'
    else:
        return 'discard'
```

### 6.2 Deduplication

```python
async def deduplicate_leads(leads: List[Dict], business_id: str) -> List[Dict]:
    """
    Removes duplicate leads within batch and against existing CRM leads.
    """
    
    # Step 1: Dedupe within current batch
    seen = set()
    unique_leads = []
    
    for lead in leads:
        # Create fingerprint based on company name + (email OR phone)
        fingerprint = generate_lead_fingerprint(lead)
        
        if fingerprint not in seen:
            seen.add(fingerprint)
            unique_leads.append(lead)
    
    # Step 2: Check against existing leads in database
    existing_fingerprints = await db.get_existing_lead_fingerprints(business_id)
    
    new_leads = [
        lead for lead in unique_leads
        if generate_lead_fingerprint(lead) not in existing_fingerprints
    ]
    
    return new_leads


def generate_lead_fingerprint(lead: Dict) -> str:
    """
    Creates unique fingerprint for lead matching.
    """
    # Normalize company name
    company = lead['company_name'].lower().strip()
    company = re.sub(r'[^\w\s]', '', company)  # Remove special chars
    company = ' '.join(company.split())  # Normalize whitespace
    
    # Use email or phone as secondary identifier
    contact = lead.get('email') or lead.get('phone') or ''
    contact = contact.lower().strip()
    
    # Generate hash
    fingerprint_string = f"{company}::{contact}"
    return hashlib.md5(fingerprint_string.encode()).hexdigest()
```

---

## 7. Component 5: CRM Storage & Organization

### 7.1 Database Schema

```sql
-- Main leads table
CREATE TABLE leads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) NOT NULL,
  
  -- Core contact info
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
  
  -- Lead metadata
  lead_score INTEGER CHECK (lead_score >= 0 AND lead_score <= 100),
  lead_tier VARCHAR(20), -- 'hot', 'warm', 'cold'
  data_completeness INTEGER,
  
  -- Validation flags
  email_valid BOOLEAN DEFAULT FALSE,
  phone_valid BOOLEAN DEFAULT FALSE,
  website_active BOOLEAN DEFAULT FALSE,
  
  -- Source tracking
  source VARCHAR(50), -- 'google_maps', 'justdial', etc.
  source_url TEXT,
  generation_batch_id UUID REFERENCES lead_generation_batches(id),
  
  -- CRM pipeline
  pipeline_stage VARCHAR(50) DEFAULT 'new', -- 'new', 'contacted', 'qualified', 'converted', 'lost'
  assigned_to UUID REFERENCES users(id), -- For multi-user workspaces
  
  -- Outreach tracking (for Step 3)
  last_contacted_at TIMESTAMP,
  contact_count INTEGER DEFAULT 0,
  last_contact_method VARCHAR(50), -- 'email', 'phone', 'whatsapp'
  notes TEXT,
  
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
  ) STORED,
  
  -- Fingerprint for deduplication
  fingerprint VARCHAR(32) UNIQUE NOT NULL
);

CREATE INDEX idx_leads_business ON leads(business_id);
CREATE INDEX idx_leads_pipeline ON leads(pipeline_stage);
CREATE INDEX idx_leads_score ON leads(lead_score DESC);
CREATE INDEX idx_leads_tier ON leads(lead_tier);
CREATE INDEX idx_leads_batch ON leads(generation_batch_id);
CREATE INDEX idx_leads_search ON leads USING GIN(search_vector);
CREATE INDEX idx_leads_fingerprint ON leads(fingerprint);


-- Lead generation batches (track each generation job)
CREATE TABLE lead_generation_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) NOT NULL,
  
  -- Job details
  status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'running', 'completed', 'failed'
  strategy_used JSONB, -- LLM-generated strategy
  settings_used JSONB, -- User settings at time of generation
  
  -- Results
  total_leads_found INTEGER DEFAULT 0,
  total_leads_valid INTEGER DEFAULT 0, -- After validation
  total_leads_stored INTEGER DEFAULT 0, -- After deduplication
  
  average_lead_score DECIMAL(5,2),
  
  -- Performance metrics
  started_at TIMESTAMP,
  completed_at TIMESTAMP,
  duration_seconds INTEGER,
  cost_usd DECIMAL(10,4),
  
  -- Error tracking
  errors JSONB, -- Array of error messages if any
  
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_batches_business ON lead_generation_batches(business_id);
CREATE INDEX idx_batches_status ON lead_generation_batches(status);


-- Lead custom fields (for dynamic schema per business)
CREATE TABLE lead_custom_fields (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id UUID REFERENCES leads(id) ON DELETE CASCADE,
  field_name VARCHAR(100) NOT NULL,
  field_value TEXT,
  field_type VARCHAR(50), -- 'text', 'number', 'date', 'url'
  
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_custom_fields_lead ON lead_custom_fields(lead_id);


-- Lead tags (for user-defined categorization)
CREATE TABLE lead_tags (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) NOT NULL,
  tag_name VARCHAR(100) NOT NULL,
  tag_color VARCHAR(7), -- Hex color code
  
  created_at TIMESTAMP DEFAULT NOW(),
  
  UNIQUE(business_id, tag_name)
);

CREATE TABLE lead_tag_assignments (
  lead_id UUID REFERENCES leads(id) ON DELETE CASCADE,
  tag_id UUID REFERENCES lead_tags(id) ON DELETE CASCADE,
  
  PRIMARY KEY (lead_id, tag_id)
);
```

### 7.2 CRM UI - Leads List View

**Page Layout:**

```
┌────────────────────────────────────────────────────────────────┐
│  [Logo]  Leads                      [+ Generate More Leads]    │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Filters: [All Leads ▼]  [Hot ▼]  [New ▼]  [Search...        ]│
│           ───────────    ─────    ─────    ─────────────────   │
│           • All (342)    • Hot    • New    🔍                  │
│           • Hot (87)     • Warm   • Contacted                  │
│           • Warm (156)   • Cold   • Qualified                  │
│           • Cold (99)             • Converted                  │
│                                   • Lost                       │
│                                                                 │
│  Batch: [Latest (Dec 13) ▼]  Sort: [Score (High→Low) ▼]      │
│                                                                 │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │ 🔥 ABC E-commerce Pvt Ltd                     Score: 92│   │
│  │ Rahul Sharma • +91-98765-43210 • rahul@abc.com        │   │
│  │ 📍 Andheri, Mumbai • E-commerce • 15 employees         │   │
│  │ 🌐 www.abcecommerce.com  💼 LinkedIn                   │   │
│  │ [📧 Email] [📞 Call] [💬 WhatsApp]        [View →]    │   │
│  └────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │ ⭐ XYZ Fashion Store                          Score: 85│   │
│  │ Priya Patel • +91-87654-32109 • priya@xyzfashion.com  │   │
│  │ 📍 Bandra, Mumbai • Retail • 8 employees               │   │
│  │ 🌐 www.xyzfashion.in  📸 @xyzfashion                   │   │
│  │ [📧 Email] [📞 Call] [💬 WhatsApp]        [View →]    │   │
│  └────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │ 🌡️ MNO Online Mart                           Score: 68│   │
│  │ Unknown • +91-76543-21098 • No email                   │   │
│  │ 📍 Pune, Maharashtra • E-commerce                      │   │
│  │ 🌐 None  💼 None                                       │   │
│  │ [📧 Email] [📞 Call] [💬 WhatsApp]        [View →]    │   │
│  └────────────────────────────────────────────────────────┘   │
│                                                                 │
│  Showing 1-25 of 342 leads                     [1] 2 3 ... 14 │
│                                                                 │
│  [◻ Select All]  [🏷️ Tag]  [👤 Assign]  [📤 Export CSV]     │
└────────────────────────────────────────────────────────────────┘
```

**Key Features:**
- **Visual scoring:** 🔥 (hot 80+), ⭐ (warm 60-79), 🌡️ (cold 40-59)
- **Quick actions:** Email, Call, WhatsApp buttons (for Step 3 integration)
- **Batch filtering:** See leads by generation batch
- **Multi-select:** Bulk operations (tag, assign, export)
- **Search:** Full-text search across company name, contact, industry

### 7.3 CRM UI - Lead Detail View

```
┌────────────────────────────────────────────────────────────────┐
│  ← Back to Leads              ABC E-commerce Pvt Ltd       [✏️] │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────┐  ┌──────────────────────────────┐│
│  │ 🔥 Lead Score: 92       │  │ Pipeline Stage:  [New ▼]    ││
│  │ Tier: Hot               │  │                              ││
│  │ Data: 95% complete      │  │ Assigned to: [Me ▼]         ││
│  │                         │  │                              ││
│  │ Source: Google Maps     │  │ Tags: [Add tag...]          ││
│  │ Found: Dec 13, 2026     │  │                              ││
│  └─────────────────────────┘  └──────────────────────────────┘│
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ 📇 Contact Information                                   │ │
│  ├──────────────────────────────────────────────────────────┤ │
│  │ Company:        ABC E-commerce Pvt Ltd                   │ │
│  │ Contact Person: Rahul Sharma                             │ │
│  │ Email:          rahul@abc.com                 ✅ Verified │ │
│  │ Phone:          +91-98765-43210               ✅ Valid    │ │
│  │ Website:        www.abcecommerce.com          ✅ Active   │ │
│  │ LinkedIn:       linkedin.com/company/abc-ecom            │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ 🏢 Business Details                                      │ │
│  ├──────────────────────────────────────────────────────────┤ │
│  │ Industry:       E-commerce, Fashion                      │ │
│  │ Company Size:   15 employees (estimated)                 │ │
│  │ Revenue:        ₹2-5 Cr/year (estimated)                 │ │
│  │ Location:       Andheri, Mumbai, Maharashtra, India      │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ 📝 Notes & Activity                                      │ │
│  ├──────────────────────────────────────────────────────────┤ │
│  │ [+ Add Note]                                             │ │
│  │                                                          │ │
│  │ Dec 13, 10:30 AM - Lead generated (Google Maps)          │ │
│  │ Dec 13, 10:35 AM - Validated (Score: 92)                 │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ 🚀 Quick Actions                                         │ │
│  ├──────────────────────────────────────────────────────────┤ │
│  │ [📧 Send Email]  [📞 Make Call]  [💬 WhatsApp Message]  │ │
│  │                                                          │ │
│  │ [🔍 Enrich Lead Data]  [🗑️ Delete Lead]                │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  [Cancel]                                     [Save Changes]   │
└────────────────────────────────────────────────────────────────┘
```

**Edit Mode Features:**
- Inline editing of all fields
- Add custom fields dynamically
- Manual data enrichment
- Change pipeline stage
- Add tags and notes

---

## 8. Workflow & Job Queue

### 8.1 Background Job Architecture

**Tech Stack:**
- **Job Queue:** Redis + Bull (Node.js) OR Celery (Python)
- **Workers:** Separate worker processes for scraping
- **Monitoring:** Bull Board (UI for job monitoring)

**Job Flow:**

```
1. User clicks "Start Now"
   ↓
2. API creates job in queue
   {
     job_id: "uuid",
     business_id: "uuid",
     strategy: {...},
     settings: {...},
     status: "pending"
   }
   ↓
3. Worker picks up job
   status → "running"
   ↓
4. Execute scraping (parallel)
   ┌─────────────┐
   │ Google Maps │ ──→ 60 leads
   └─────────────┘
   ┌─────────────┐
   │  JustDial   │ ──→ 30 leads
   └─────────────┘
   ┌─────────────┐
   │  IndiaMART  │ ──→ 15 leads
   └─────────────┘
   ↓
5. Merge results → 105 leads (raw)
   ↓
6. Validate & score → 95 leads (valid)
   ↓
7. Deduplicate → 87 leads (unique)
   ↓
8. Store in database
   ↓
9. Update job status → "completed"
   ↓
10. Notify user (email, in-app notification)
```

### 8.2 Real-Time Progress Updates

**WebSocket Connection:**
- Client connects to WebSocket on job start
- Server pushes progress updates:

```javascript
// Client receives updates
{
  "job_id": "uuid",
  "status": "running",
  "progress": 65,
  "message": "Scraped 65/105 leads from Google Maps...",
  "leads_found": 65,
  "leads_valid": 58,
  "current_source": "google_maps"
}
```

**UI Progress Bar:**
```
┌────────────────────────────────────────────────┐
│  🔄 Generating Leads...                        │
│                                                │
│  [████████████████░░░░░░] 65%                 │
│                                                │
│  Scraped 65/105 leads from Google Maps        │
│  Validated 58 leads so far                    │
│                                                │
│  Estimated time remaining: 8 minutes           │
│                                                │
│  [Cancel Job]                                  │
└────────────────────────────────────────────────┘
```

---

## 9. Error Handling & Recovery

### 9.1 Common Failure Scenarios

**Scenario 1: Scraper Blocked/Rate Limited**
- **Detection:** HTTP 429, 403, or CAPTCHA page
- **Response:** 
  - Switch to fallback proxy
  - Slow down rate (increase delay to 10s)
  - If still blocked, skip source and continue with others
  - Log error for manual review

**Scenario 2: No Leads Found**
- **Detection:** All scrapers return 0 results
- **Response:**
  - Notify user: "No leads found matching your criteria"
  - Suggest: Broaden geographic area or adjust filters
  - Offer: Manual lead import option

**Scenario 3: Low Quality Leads (all <60 score)**
- **Detection:** Average lead score <50
- **Response:**
  - Notify user: "Lead quality below threshold"
  - Show leads anyway with warning
  - Suggest: Refine target customer profile in settings

**Scenario 4: Job Timeout (>1 hour)**
- **Detection:** Job running for >60 minutes
- **Response:**
  - Auto-cancel job
  - Save partial results (leads found so far)
  - Notify user: "Job timed out, saved X leads"

**Scenario 5: Worker Crash**
- **Detection:** Worker process dies mid-job
- **Response:**
  - Job status stuck in "running"
  - Cron job detects stale jobs (running >2 hours)
  - Auto-retry job once
  - If retry fails, mark as "failed" and notify user

### 9.2 Monitoring & Alerts

**Metrics to Track:**
- Job success rate (target: >95%)
- Average job duration (target: <30 mins)
- Lead quality score (target: avg >70)
- Scraper success rate per source
- Cost per lead (target: <$0.01)

**Alerts:**
- Email admin if job success rate <90% (over 24h)
- Email admin if any scraper fails >50% of time
- Slack notification on critical errors (all scrapers down)

---

## 10. Cost Management & Optimization

### 10.1 Cost Tracking Per Job

**Store in database:**
```sql
ALTER TABLE lead_generation_batches
ADD COLUMN cost_breakdown JSONB;

-- Example data:
{
  "vps": 0.06,
  "llm_calls": 0.03,
  "proxies": 0.20,
  "captcha": 0.10,
  "email_validation": 0.15,
  "total": 0.54
}
```

### 10.2 Budget Limits

**Per-User Budget:**
- Trial users: $1 per generation (hard limit)
- Paid users: $50/month unlimited OR $0.01/lead pay-as-you-go

**Enforcement:**
```python
async def check_budget_before_job(user_id: str, estimated_cost: float):
    """
    Check if user has budget for this job.
    """
    user = await db.get_user(user_id)
    
    if user.plan == "trial":
        # Check if already used trial budget
        trial_usage = await db.get_trial_usage(user_id)
        if trial_usage.total_cost >= 1.0:
            raise InsufficientBudgetError("Trial budget exhausted. Please upgrade.")
    
    elif user.plan == "pay_as_you_go":
        balance = await db.get_user_balance(user_id)
        if balance < estimated_cost:
            raise InsufficientBudgetError(f"Insufficient balance. Need ${estimated_cost}, have ${balance}")
    
    # Unlimited plan: no check needed
    return True
```

### 10.3 Cost Optimization Strategies

**Dynamic Source Selection:**
- If budget is tight, skip expensive sources (LinkedIn API)
- Prioritize free sources (Google Maps, JustDial)

**Smart Scraping:**
- If user needs 100 leads, don't scrape 500 and filter
- Target exactly 100-120, stop when quota reached

**Caching:**
- Cache scraped company data for 30 days
- If same company appears in multiple searches, reuse cached data

---

## 11. Testing Strategy

### 11.1 Unit Tests

**Scrapers:**
- Test each scraper with mock HTML responses
- Verify correct data extraction
- Test error handling (blocked, timeout, etc.)

**Validation:**
- Test email/phone validation logic
- Test lead scoring algorithm
- Test deduplication logic

### 11.2 Integration Tests

**End-to-End Flow:**
1. Create test business profile
2. Generate leads (use test data sources)
3. Verify leads stored in database
4. Check data quality scores
5. Verify no duplicates

### 11.3 Manual Testing

**Real-World Test:**
- Use your own business or a friend's
- Generate 50-100 real leads
- Manually verify quality (call 10-20 leads)
- Measure accuracy rate

**Target Metrics:**
- >90% valid contact info
- >70% leads match target profile
- <5% duplicates

---

## 12. Launch Checklist

### 12.1 Technical Readiness

- [ ] All scrapers implemented and tested
- [ ] LLM strategy generation working
- [ ] Validation pipeline tested
- [ ] CRM UI functional (list, detail, search, filter)
- [ ] Job queue & workers deployed
- [ ] Real-time progress updates working
- [ ] Error handling & recovery tested
- [ ] Database indexed for performance
- [ ] WebSocket connections stable
- [ ] Cost tracking implemented
- [ ] Budget limits enforced

### 12.2 Data Quality Verification

- [ ] Generate 1000 test leads across 10 different business profiles
- [ ] Manually verify 100 random leads (10% sample)
- [ ] Confirm >90% accuracy rate
- [ ] Confirm >75% average lead score
- [ ] Confirm <2% duplicate rate

### 12.3 Cost Verification

- [ ] Run 10 trial generation jobs
- [ ] Track actual costs per job
- [ ] Confirm <$1 per job
- [ ] Identify cost optimization opportunities

### 12.4 User Experience

- [ ] Settings popup is clear and intuitive
- [ ] Progress updates are informative
- [ ] CRM is easy to navigate
- [ ] Lead details are comprehensive
- [ ] Export functionality works
- [ ] Mobile-responsive design

---

## 13. Future Enhancements (Post-MVP)

### Phase 2 Features:

1. **Lead Enrichment on Demand**
   - User clicks "Enrich" on individual lead
   - System scrapes additional data sources for that specific company
   - Cost: $0.10 per enrichment

2. **AI-Powered Lead Scoring 2.0**
   - Train ML model on conversion data
   - Predict likelihood of lead converting
   - Prioritize high-conversion-probability leads

3. **Scheduled Lead Generation**
   - Auto-generate 50 new leads every Monday
   - Keep CRM always fresh with new prospects

4. **Lead Import**
   - Upload CSV of existing leads
   - System validates, scores, and merges with generated leads

5. **Advanced Filters**
   - Company revenue range
   - Funding stage (for startups)
   - Technology stack (for B2B SaaS)
   - Employee growth rate

6. **Duplicate Detection Across Businesses**
   - Prevent multiple businesses from targeting same leads
   - Or allow but flag: "Also targeted by 2 other users"

7. **Lead Marketplace**
   - Sell unused leads to other users
   - Buy pre-qualified leads from marketplace

---

## 14. Open Questions

### 14.1 Technical Decisions

- [ ] **Database:** PostgreSQL self-hosted or Supabase managed?
- [ ] **Job Queue:** Bull (Node) or Celery (Python)?
- [ ] **Frontend:** Next.js or separate React SPA?
- [ ] **Scraping:** Playwright (heavy, accurate) or Puppeteer (lighter)?
- [ ] **Hosting:** Single VPS or distributed (workers on separate servers)?

### 14.2 Business Decisions

- [ ] **Pricing:** How much to charge after trial?
- [ ] **Lead limits:** Cap leads per trial user to prevent abuse?
- [ ] **Data retention:** How long to keep leads in CRM?
- [ ] **Multi-workspace:** Charge per workspace or per user?

### 14.3 Legal/Compliance

- [ ] **Terms of Service:** What's allowed/not allowed with scraped data?
- [ ] **Privacy:** How to handle GDPR (if targeting EU customers later)?
- [ ] **Scraping legality:** Get legal review for Indian market?

---

## 15. Summary

**What we're building:**
An intelligent lead generation engine that automatically finds, validates, and organizes high-quality leads for Indian businesses, all within a $0.50-1.00 per trial customer budget.

**Key innovations:**
1. LLM decides entire strategy (no manual configuration)
2. Multi-source scraping with smart fallbacks
3. Aggressive quality filtering (only store good leads)
4. Dynamic lead schema per business type
5. Real-time progress updates

**Success criteria:**
- Trial users get 50-100 quality leads for free
- >80% say "these leads match my business"
- >20% convert to paid (proves value)
- <$1 cost per trial customer

**Next steps:**
1. Finalize tech stack decisions
2. Build scraper modules (start with Google Maps)
3. Implement validation pipeline
4. Build CRM UI
5. Test with real businesses
6. Launch beta

---

**Document End**
