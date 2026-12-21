# Database Setup Guide

This guide explains how to set up the Supabase PostgreSQL database for the AI Lead Generation SaaS platform.

## Prerequisites

- Supabase account (free tier is sufficient)
- Database schema requirements met per design.md

## Step 1: Create Supabase Project

1. Go to [Supabase Dashboard](https://app.supabase.com)
2. Click "New Project"
3. Fill in project details:
   - **Name**: AI Lead Gen (or your preferred name)
   - **Database Password**: Generate a strong password (save this!)
   - **Region**: Choose closest to your users (e.g., Mumbai for India-focused app)
   - **Pricing Plan**: Free (includes 500MB database, 50K monthly active users)
4. Click "Create new project"
5. Wait 2-3 minutes for provisioning

## Step 2: Get Connection Details

Once your project is ready:

1. Navigate to **Project Settings** → **API**
2. Copy the following values:
   - **Project URL** (looks like `https://xxxxx.supabase.co`)
   - **anon public** key (starts with `eyJ...`)
   - **service_role** key (starts with `eyJ...` - **keep secret!**)

3. Navigate to **Project Settings** → **Database**
4. Note your **Connection String** for direct access (optional)

## Step 3: Configure Environment Variables

Update your `.env` file in the backend directory:

```bash
# Supabase Configuration
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=your_anon_public_key_here
# For admin operations, use service_role key (keep secure!)
# SUPABASE_SERVICE_KEY=your_service_role_key_here
```

## Step 4: Execute Database Schema

### Option A: Using Supabase SQL Editor (Recommended)

1. Go to **SQL Editor** in Supabase Dashboard
2. Click "New query"
3. Copy the entire contents of `schema.sql`
4. Paste into the SQL editor
5. Click "Run" (or press Ctrl+Enter)
6. Verify all tables and indexes are created successfully

### Option B: Using PostgreSQL Client

```bash
# Install psql if not already installed
# Windows: Download from postgresql.org
# Mac: brew install postgresql
# Linux: sudo apt-get install postgresql-client

# Connect using connection string from Supabase dashboard
psql "postgresql://postgres:[YOUR-PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres"

# Execute schema
\i schema.sql

# Verify tables
\dt
```

### Option C: Using Python Script

```bash
# From backend directory
python database/migrate.py
```

## Step 5: Verify Installation

After running the schema, verify the following:

### Check Tables Created

In Supabase SQL Editor, run:

```sql
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
ORDER BY table_name;
```

Expected tables:
- workspaces
- workspace_members
- businesses
- leads
- lead_generation_batches
- lead_generation_settings
- job_status

### Check RLS Policies

```sql
SELECT schemaname, tablename, policyname 
FROM pg_policies 
WHERE schemaname = 'public';
```

You should see multiple policies for each table ensuring workspace isolation.

### Check Indexes

```sql
SELECT tablename, indexname 
FROM pg_indexes 
WHERE schemaname = 'public' 
ORDER BY tablename, indexname;
```

Important indexes to verify:
- `idx_leads_search` (GIN index for full-text search)
- `idx_leads_fingerprint` (for deduplication)
- `idx_leads_score` (for lead ranking)
- `idx_businesses_workspace` (for workspace queries)

### Check Views

```sql
SELECT table_name 
FROM information_schema.views 
WHERE table_schema = 'public';
```

Expected views:
- lead_statistics
- batch_statistics

## Step 6: Test Database Connection

Run the connection test script:

```bash
# From backend directory
cd app
python -c "from db.supabase import supabase; print('Connection successful!' if supabase else 'Connection failed')"
```

Expected output:
```
INFO:app.db.supabase:Supabase client initialized
Connection successful!
```

## Step 7: Seed Initial Data (Optional)

For development/testing, you can seed sample data:

```bash
python database/seed.py
```

This will create:
- A sample workspace
- A sample business profile
- Sample leads with various tiers

## Database Schema Overview

### Core Tables

1. **workspaces**: Multi-tenant containers for businesses
2. **workspace_members**: User membership and roles
3. **businesses**: Enriched business profiles
4. **leads**: Generated leads with scoring and validation
5. **lead_generation_batches**: Job execution history
6. **lead_generation_settings**: Per-business configuration
7. **job_status**: Real-time job progress tracking

### Key Features

- **Row-Level Security (RLS)**: Automatic workspace isolation
- **Full-Text Search**: Optimized lead search with GIN indexes
- **Deduplication**: Fingerprint-based duplicate detection
- **Audit Trail**: Automatic `created_at` and `updated_at` timestamps
- **Referential Integrity**: Foreign keys with CASCADE deletes

## Security Considerations

### RLS Policies

All tables have RLS enabled with policies ensuring:
- Users can only access workspaces they're members of
- Viewers have read-only access
- Members can create/update (not delete)
- Owners/Admins have full control

### API Key Usage

- **anon key**: Use in backend for user operations (respects RLS)
- **service_role key**: Use only for admin operations (bypasses RLS)
- Never expose service_role key to frontend!

### Password Security

- Supabase handles password hashing with bcrypt
- JWT tokens expire after 30 minutes (configurable)
- Refresh tokens have 7-day expiration

## Monitoring and Maintenance

### Database Usage

Monitor your usage in **Project Settings** → **Usage**:
- Database size (500MB limit on free tier)
- Monthly active users (50K limit)
- API requests
- Egress bandwidth

### Performance

Key indexes for performance:
- Lead search: `idx_leads_search` (GIN)
- Lead filtering: `idx_leads_pipeline`, `idx_leads_tier`
- Deduplication: `idx_leads_fingerprint`
- Workspace queries: `idx_businesses_workspace`

### Backups

Supabase free tier includes:
- Daily automated backups (retained for 7 days)
- Point-in-time recovery (PITR) not available on free tier
- Manual backups: Use pg_dump or Supabase dashboard

```bash
# Manual backup
pg_dump "postgresql://postgres:[PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres" > backup.sql
```

## Troubleshooting

### "relation does not exist" Error

**Cause**: Schema not executed or not in correct schema
**Solution**: Run schema.sql again in SQL Editor

### "permission denied" Error

**Cause**: RLS policies blocking access
**Solution**: Verify user is member of workspace

### "duplicate key value" Error

**Cause**: Attempting to insert duplicate fingerprint
**Solution**: This is expected behavior for deduplication

### Connection Timeout

**Cause**: Network issues or incorrect connection string
**Solution**: Verify SUPABASE_URL in .env, check firewall settings

### High Database Size

**Cause**: Too many leads or large JSONB fields
**Solution**: 
- Archive old batches
- Compress large JSONB data
- Upgrade to paid tier if needed

## Upgrade Path

When ready to scale beyond free tier:

**Pro Tier ($25/month)**:
- 8GB database
- 100K monthly active users
- 7-day PITR
- Daily backups retained for 14 days

**Production Considerations**:
- Enable connection pooling (Supabase Pooler)
- Set up read replicas for scaling
- Implement database monitoring
- Regular backup testing

## Support

- Supabase Docs: https://supabase.com/docs
- Community Discord: https://discord.supabase.com
- GitHub Issues: https://github.com/supabase/supabase/issues

## Next Steps

After database setup:
1. ✅ Configure authentication (Supabase Auth is pre-configured)
2. ✅ Test API endpoints with database
3. ✅ Set up Celery workers for background jobs
4. ✅ Implement lead generation scrapers
5. ✅ Deploy backend to DigitalOcean

---

**Last Updated**: 2024-12-13  
**Schema Version**: 1.0  
**Tested With**: Supabase Free Tier, PostgreSQL 15
