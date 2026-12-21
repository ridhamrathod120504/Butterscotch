-- ============================================================================
-- AI Lead Generation SaaS - Database Schema
-- ============================================================================
-- This schema supports multi-tenant workspaces with businesses and leads.
-- Designed for Supabase PostgreSQL with Row-Level Security (RLS).
-- ============================================================================

-- ============================================================================
-- TABLE: workspaces
-- Purpose: Multi-tenant container for businesses and teams
-- ============================================================================
CREATE TABLE IF NOT EXISTS workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(255) NOT NULL,
  owner_id UUID REFERENCES auth.users(id) ON DELETE CASCADE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_workspaces_owner ON workspaces(owner_id);

-- ============================================================================
-- TABLE: workspace_members
-- Purpose: Manage workspace access and roles
-- ============================================================================
CREATE TABLE IF NOT EXISTS workspace_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE NOT NULL,
  user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
  role VARCHAR(50) DEFAULT 'member' NOT NULL CHECK (role IN ('owner', 'admin', 'member', 'viewer')),
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  UNIQUE(workspace_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_members_workspace ON workspace_members(workspace_id);
CREATE INDEX IF NOT EXISTS idx_members_user ON workspace_members(user_id);

-- ============================================================================
-- TABLE: businesses
-- Purpose: Store enriched business profiles for lead generation
-- ============================================================================
CREATE TABLE IF NOT EXISTS businesses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id) ON DELETE CASCADE NOT NULL,
  
  -- Core fields
  company_name VARCHAR(255) NOT NULL,
  industry VARCHAR(100),
  sub_industry VARCHAR(100),
  company_size VARCHAR(50),
  geographic_focus JSONB DEFAULT '[]'::jsonb,
  
  -- URLs
  website_url VARCHAR(500),
  linkedin_url VARCHAR(500),
  social_urls JSONB DEFAULT '{}'::jsonb,
  
  -- Business details
  primary_offerings JSONB DEFAULT '[]'::jsonb,
  value_proposition TEXT,
  pricing_model JSONB DEFAULT '{}'::jsonb,
  
  -- Target customer
  customer_type VARCHAR(20),
  target_industries JSONB DEFAULT '[]'::jsonb,
  target_demographics JSONB DEFAULT '{}'::jsonb,
  customer_pain_points JSONB DEFAULT '[]'::jsonb,
  
  -- Lead gen context
  current_lead_sources JSONB DEFAULT '[]'::jsonb,
  ideal_lead_profile TEXT,
  monthly_lead_target INTEGER,
  
  -- Additional
  competitors JSONB DEFAULT '[]'::jsonb,
  unique_selling_points JSONB DEFAULT '[]'::jsonb,
  tone_of_voice VARCHAR(50),
  
  -- Metadata
  enrichment_status VARCHAR(50) DEFAULT 'pending' CHECK (enrichment_status IN ('pending', 'enriching', 'completed', 'failed', 'needs_followup')),
  quality_score INTEGER CHECK (quality_score >= 0 AND quality_score <= 100),
  confidence_scores JSONB DEFAULT '{}'::jsonb,
  
  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  enriched_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_businesses_workspace ON businesses(workspace_id);
CREATE INDEX IF NOT EXISTS idx_businesses_status ON businesses(enrichment_status);
CREATE INDEX IF NOT EXISTS idx_businesses_created ON businesses(created_at DESC);

-- ============================================================================
-- TABLE: leads
-- Purpose: Store generated leads with validation and scoring
-- ============================================================================
CREATE TABLE IF NOT EXISTS leads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE NOT NULL,
  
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
  lead_tier VARCHAR(20) CHECK (lead_tier IN ('hot', 'warm', 'cold')),
  data_completeness INTEGER CHECK (data_completeness >= 0 AND data_completeness <= 100),
  score_breakdown JSONB DEFAULT '{}'::jsonb,
  
  -- Validation
  email_valid BOOLEAN DEFAULT FALSE,
  phone_valid BOOLEAN DEFAULT FALSE,
  website_active BOOLEAN DEFAULT FALSE,
  
  -- Source
  source VARCHAR(50),
  source_url TEXT,
  generation_batch_id UUID,
  
  -- CRM pipeline
  pipeline_stage VARCHAR(50) DEFAULT 'new' CHECK (pipeline_stage IN ('new', 'contacted', 'qualified', 'proposal', 'negotiation', 'won', 'lost', 'archived')),
  assigned_to UUID REFERENCES auth.users(id),
  
  -- Outreach tracking
  last_contacted_at TIMESTAMP WITH TIME ZONE,
  contact_count INTEGER DEFAULT 0,
  last_contact_method VARCHAR(50),
  notes TEXT,
  
  -- Deduplication
  fingerprint VARCHAR(32) NOT NULL,
  
  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  validated_at TIMESTAMP WITH TIME ZONE,
  
  -- Full-text search
  search_vector tsvector GENERATED ALWAYS AS (
    to_tsvector('english', 
      coalesce(company_name, '') || ' ' || 
      coalesce(contact_person_name, '') || ' ' ||
      coalesce(industry, '') || ' ' ||
      coalesce(city, '')
    )
  ) STORED
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_leads_business ON leads(business_id);
CREATE INDEX IF NOT EXISTS idx_leads_pipeline ON leads(pipeline_stage);
CREATE INDEX IF NOT EXISTS idx_leads_score ON leads(lead_score DESC);
CREATE INDEX IF NOT EXISTS idx_leads_tier ON leads(lead_tier);
CREATE INDEX IF NOT EXISTS idx_leads_fingerprint ON leads(fingerprint);
CREATE INDEX IF NOT EXISTS idx_leads_search ON leads USING GIN(search_vector);
CREATE INDEX IF NOT EXISTS idx_leads_batch ON leads(generation_batch_id);
CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_leads_assigned ON leads(assigned_to);

-- Unique constraint for deduplication per business
CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_unique_fingerprint_business ON leads(business_id, fingerprint);

-- ============================================================================
-- TABLE: lead_generation_batches
-- Purpose: Track lead generation job execution and results
-- ============================================================================
CREATE TABLE IF NOT EXISTS lead_generation_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE NOT NULL,
  
  -- Job details
  status VARCHAR(50) DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'completed', 'failed', 'cancelled')),
  strategy_used JSONB DEFAULT '{}'::jsonb,
  settings_used JSONB DEFAULT '{}'::jsonb,
  
  -- Results
  total_leads_found INTEGER DEFAULT 0,
  total_leads_valid INTEGER DEFAULT 0,
  total_leads_stored INTEGER DEFAULT 0,
  total_leads_duplicates INTEGER DEFAULT 0,
  average_lead_score DECIMAL(5,2),
  
  -- Performance
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  duration_seconds INTEGER,
  cost_usd DECIMAL(10,4),
  
  -- Errors
  errors JSONB DEFAULT '[]'::jsonb,
  
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_batches_business ON lead_generation_batches(business_id);
CREATE INDEX IF NOT EXISTS idx_batches_status ON lead_generation_batches(status);
CREATE INDEX IF NOT EXISTS idx_batches_created ON lead_generation_batches(created_at DESC);

-- ============================================================================
-- TABLE: lead_generation_settings
-- Purpose: Store lead generation configuration per business
-- ============================================================================
CREATE TABLE IF NOT EXISTS lead_generation_settings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID REFERENCES businesses(id) ON DELETE CASCADE NOT NULL,
  
  -- Settings
  target_lead_count INTEGER DEFAULT 100,
  schedule_type VARCHAR(20) DEFAULT 'manual' CHECK (schedule_type IN ('manual', 'daily', 'weekly', 'monthly')),
  schedule_time TIME,
  schedule_day VARCHAR(20),
  next_run_at TIMESTAMP WITH TIME ZONE,
  is_active BOOLEAN DEFAULT TRUE,
  
  -- Filters
  geographic_filters JSONB DEFAULT '[]'::jsonb,
  industry_inclusions JSONB DEFAULT '[]'::jsonb,
  industry_exclusions JSONB DEFAULT '[]'::jsonb,
  company_exclusions JSONB DEFAULT '[]'::jsonb,
  
  -- Quality
  minimum_lead_score INTEGER DEFAULT 60 CHECK (minimum_lead_score >= 0 AND minimum_lead_score <= 100),
  require_email BOOLEAN DEFAULT TRUE,
  require_phone BOOLEAN DEFAULT TRUE,
  require_linkedin BOOLEAN DEFAULT FALSE,
  exclude_duplicates BOOLEAN DEFAULT TRUE,
  
  -- LLM strategy
  generated_strategy JSONB DEFAULT '{}'::jsonb,
  
  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  
  UNIQUE(business_id)
);

CREATE INDEX IF NOT EXISTS idx_settings_business ON lead_generation_settings(business_id);
CREATE INDEX IF NOT EXISTS idx_settings_schedule ON lead_generation_settings(next_run_at) WHERE is_active = TRUE;

-- ============================================================================
-- TABLE: job_status
-- Purpose: Track background job progress for real-time updates
-- ============================================================================
CREATE TABLE IF NOT EXISTS job_status (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_type VARCHAR(50) NOT NULL CHECK (job_type IN ('enrichment', 'lead_generation', 'validation')),
  entity_id UUID NOT NULL, -- business_id or batch_id
  user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
  
  status VARCHAR(50) DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'completed', 'failed', 'cancelled')),
  progress INTEGER DEFAULT 0 CHECK (progress >= 0 AND progress <= 100),
  current_step VARCHAR(255),
  message TEXT,
  
  -- Results
  result JSONB DEFAULT '{}'::jsonb,
  error TEXT,
  
  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_job_status_entity ON job_status(entity_id);
CREATE INDEX IF NOT EXISTS idx_job_status_user ON job_status(user_id);
CREATE INDEX IF NOT EXISTS idx_job_status_type ON job_status(job_type);
CREATE INDEX IF NOT EXISTS idx_job_status_created ON job_status(created_at DESC);

-- ============================================================================
-- ROW-LEVEL SECURITY (RLS) POLICIES
-- ============================================================================

-- Enable RLS on all tables
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE businesses ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_generation_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_generation_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_status ENABLE ROW LEVEL SECURITY;

-- Workspaces: Users can only access workspaces they are members of
DROP POLICY IF EXISTS "Users can view their workspaces" ON workspaces;
CREATE POLICY "Users can view their workspaces" ON workspaces
  FOR SELECT
  USING (
    id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create workspaces" ON workspaces;
CREATE POLICY "Users can create workspaces" ON workspaces
  FOR INSERT
  WITH CHECK (owner_id = auth.uid());

DROP POLICY IF EXISTS "Owners can update their workspaces" ON workspaces;
CREATE POLICY "Owners can update their workspaces" ON workspaces
  FOR UPDATE
  USING (owner_id = auth.uid())
  WITH CHECK (owner_id = auth.uid());

DROP POLICY IF EXISTS "Owners can delete their workspaces" ON workspaces;
CREATE POLICY "Owners can delete their workspaces" ON workspaces
  FOR DELETE
  USING (owner_id = auth.uid());

-- Workspace Members: Users can view their own membership rows (avoids RLS self-recursion)
CREATE OR REPLACE FUNCTION is_workspace_admin(ws_id UUID)
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM workspace_members
    WHERE workspace_id = ws_id
      AND user_id = auth.uid()
      AND role IN ('owner', 'admin')
  );
$$ LANGUAGE sql SECURITY DEFINER STABLE;

DROP POLICY IF EXISTS "Users can view workspace members" ON workspace_members;
CREATE POLICY "Users can view workspace members" ON workspace_members
  FOR SELECT
  USING (user_id = auth.uid());

DROP POLICY IF EXISTS "Owners and admins can manage members" ON workspace_members;
CREATE POLICY "Owners and admins can manage members" ON workspace_members
  FOR ALL
  USING (is_workspace_admin(workspace_id));

-- Businesses: Workspace isolation
DROP POLICY IF EXISTS "Users can view workspace businesses" ON businesses;
CREATE POLICY "Users can view workspace businesses" ON businesses
  FOR SELECT
  USING (
    workspace_id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Members can create businesses" ON businesses;
CREATE POLICY "Members can create businesses" ON businesses
  FOR INSERT
  WITH CHECK (
    workspace_id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid() AND role IN ('owner', 'admin', 'member')
    )
  );

DROP POLICY IF EXISTS "Members can update businesses" ON businesses;
CREATE POLICY "Members can update businesses" ON businesses
  FOR UPDATE
  USING (
    workspace_id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid() AND role IN ('owner', 'admin', 'member')
    )
  );

DROP POLICY IF EXISTS "Owners and admins can delete businesses" ON businesses;
CREATE POLICY "Owners and admins can delete businesses" ON businesses
  FOR DELETE
  USING (
    workspace_id IN (
      SELECT workspace_id FROM workspace_members
      WHERE user_id = auth.uid() AND role IN ('owner', 'admin')
    )
  );

-- Leads: Workspace isolation through business relationship
DROP POLICY IF EXISTS "Users can view workspace leads" ON leads;
CREATE POLICY "Users can view workspace leads" ON leads
  FOR SELECT
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid()
      )
    )
  );

DROP POLICY IF EXISTS "Members can create leads" ON leads;
CREATE POLICY "Members can create leads" ON leads
  FOR INSERT
  WITH CHECK (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid() AND role IN ('owner', 'admin', 'member')
      )
    )
  );

DROP POLICY IF EXISTS "Members can update leads" ON leads;
CREATE POLICY "Members can update leads" ON leads
  FOR UPDATE
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid() AND role IN ('owner', 'admin', 'member')
      )
    )
  );

DROP POLICY IF EXISTS "Owners and admins can delete leads" ON leads;
CREATE POLICY "Owners and admins can delete leads" ON leads
  FOR DELETE
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid() AND role IN ('owner', 'admin')
      )
    )
  );

-- Lead Generation Batches: Workspace isolation
DROP POLICY IF EXISTS "Users can view workspace batches" ON lead_generation_batches;
CREATE POLICY "Users can view workspace batches" ON lead_generation_batches
  FOR SELECT
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid()
      )
    )
  );

DROP POLICY IF EXISTS "System can manage batches" ON lead_generation_batches;
CREATE POLICY "System can manage batches" ON lead_generation_batches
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

-- Lead Generation Settings: Workspace isolation
DROP POLICY IF EXISTS "Users can view workspace settings" ON lead_generation_settings;
CREATE POLICY "Users can view workspace settings" ON lead_generation_settings
  FOR SELECT
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid()
      )
    )
  );

DROP POLICY IF EXISTS "Members can manage settings" ON lead_generation_settings;
CREATE POLICY "Members can manage settings" ON lead_generation_settings
  FOR ALL
  USING (
    business_id IN (
      SELECT id FROM businesses
      WHERE workspace_id IN (
        SELECT workspace_id FROM workspace_members
        WHERE user_id = auth.uid() AND role IN ('owner', 'admin', 'member')
      )
    )
  );

-- Job Status: User isolation
DROP POLICY IF EXISTS "Users can view their jobs" ON job_status;
CREATE POLICY "Users can view their jobs" ON job_status
  FOR SELECT
  USING (user_id = auth.uid());

DROP POLICY IF EXISTS "Users can manage their jobs" ON job_status;
CREATE POLICY "Users can manage their jobs" ON job_status
  FOR ALL
  USING (user_id = auth.uid());

-- ============================================================================
-- FUNCTIONS AND TRIGGERS
-- ============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Triggers for updated_at
DROP TRIGGER IF EXISTS update_workspaces_updated_at ON workspaces;
CREATE TRIGGER update_workspaces_updated_at BEFORE UPDATE ON workspaces
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_businesses_updated_at ON businesses;
CREATE TRIGGER update_businesses_updated_at BEFORE UPDATE ON businesses
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_leads_updated_at ON leads;
CREATE TRIGGER update_leads_updated_at BEFORE UPDATE ON leads
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_settings_updated_at ON lead_generation_settings;
CREATE TRIGGER update_settings_updated_at BEFORE UPDATE ON lead_generation_settings
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_job_status_updated_at ON job_status;
CREATE TRIGGER update_job_status_updated_at BEFORE UPDATE ON job_status
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Function to auto-add workspace owner as member
CREATE OR REPLACE FUNCTION add_owner_as_member()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO workspace_members (workspace_id, user_id, role)
  VALUES (NEW.id, NEW.owner_id, 'owner');
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS add_workspace_owner_member ON workspaces;
CREATE TRIGGER add_workspace_owner_member AFTER INSERT ON workspaces
  FOR EACH ROW EXECUTE FUNCTION add_owner_as_member();

-- ============================================================================
-- UTILITY VIEWS
-- ============================================================================

-- View for lead statistics per business
CREATE OR REPLACE VIEW lead_statistics AS
SELECT
  b.id AS business_id,
  b.company_name,
  COUNT(l.id) AS total_leads,
  COUNT(l.id) FILTER (WHERE l.lead_tier = 'hot') AS hot_leads,
  COUNT(l.id) FILTER (WHERE l.lead_tier = 'warm') AS warm_leads,
  COUNT(l.id) FILTER (WHERE l.lead_tier = 'cold') AS cold_leads,
  AVG(l.lead_score)::DECIMAL(5,2) AS average_score,
  COUNT(l.id) FILTER (WHERE l.pipeline_stage = 'new') AS new_leads,
  COUNT(l.id) FILTER (WHERE l.pipeline_stage = 'contacted') AS contacted_leads,
  COUNT(l.id) FILTER (WHERE l.pipeline_stage = 'qualified') AS qualified_leads,
  COUNT(l.id) FILTER (WHERE l.email_valid = TRUE) AS leads_with_email,
  COUNT(l.id) FILTER (WHERE l.phone_valid = TRUE) AS leads_with_phone
FROM businesses b
LEFT JOIN leads l ON b.id = l.business_id
GROUP BY b.id, b.company_name;

-- View for batch statistics
CREATE OR REPLACE VIEW batch_statistics AS
SELECT
  lgb.id AS batch_id,
  lgb.business_id,
  b.company_name,
  lgb.status,
  lgb.total_leads_found,
  lgb.total_leads_valid,
  lgb.total_leads_stored,
  lgb.average_lead_score,
  lgb.duration_seconds,
  lgb.cost_usd,
  CASE 
    WHEN lgb.total_leads_stored > 0 THEN (lgb.cost_usd / lgb.total_leads_stored)::DECIMAL(10,4)
    ELSE 0
  END AS cost_per_lead,
  lgb.created_at,
  lgb.completed_at
FROM lead_generation_batches lgb
JOIN businesses b ON lgb.business_id = b.id;

-- ============================================================================
-- COMMENTS FOR DOCUMENTATION
-- ============================================================================

COMMENT ON TABLE workspaces IS 'Multi-tenant workspaces for isolating business data';
COMMENT ON TABLE workspace_members IS 'User membership and roles within workspaces';
COMMENT ON TABLE businesses IS 'Enriched business profiles for lead generation';
COMMENT ON TABLE leads IS 'Generated and validated lead contacts with scoring';
COMMENT ON TABLE lead_generation_batches IS 'Historical record of lead generation jobs';
COMMENT ON TABLE lead_generation_settings IS 'Configuration for automated lead generation';
COMMENT ON TABLE job_status IS 'Real-time status tracking for background jobs';

COMMENT ON COLUMN leads.fingerprint IS 'MD5 hash of normalized company_name + phone for deduplication';
COMMENT ON COLUMN leads.search_vector IS 'Full-text search index for lead discovery';
COMMENT ON COLUMN businesses.quality_score IS 'Overall quality score (0-100) based on data completeness';
COMMENT ON COLUMN leads.lead_score IS 'Quality score (0-100) based on completeness, match, and reachability';

-- ============================================================================
-- END OF SCHEMA
-- ============================================================================
