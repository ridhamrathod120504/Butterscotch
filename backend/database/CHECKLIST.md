# Database Setup Checklist

Use this checklist to complete Task 1.2: Configure Supabase project and database schema

## Pre-requisites
- [ ] Backend dependencies installed (`pip install -r requirements.txt`)
- [ ] Supabase account created (free at supabase.com)

## Setup Steps

### 1. Create Supabase Project
- [ ] Go to https://app.supabase.com
- [ ] Click "New Project"
- [ ] Enter project name: `ai-lead-gen` (or your choice)
- [ ] Generate and save database password
- [ ] Select region: Asia South (Mumbai) or closest
- [ ] Click "Create new project"
- [ ] Wait 2-3 minutes for provisioning

### 2. Get API Credentials
- [ ] Navigate to **Settings** → **API**
- [ ] Copy **Project URL** (e.g., `https://xxxxx.supabase.co`)
- [ ] Copy **anon public** key (starts with `eyJ...`)
- [ ] Save both values securely

### 3. Configure Backend Environment
- [ ] Copy `.env.example` to `.env`:
  ```bash
  cp backend/.env.example backend/.env
  ```
- [ ] Edit `.env` file
- [ ] Set `SUPABASE_URL` to your Project URL
- [ ] Set `SUPABASE_KEY` to your anon public key
- [ ] Save file

### 4. Execute Database Schema
- [ ] Go to **SQL Editor** in Supabase Dashboard
- [ ] Click "New query"
- [ ] Open `backend/database/schema.sql`
- [ ] Copy ALL contents (Ctrl+A, Ctrl+C)
- [ ] Paste into SQL Editor
- [ ] Click "Run" or press Ctrl+Enter
- [ ] Wait for "Success. No rows returned" message
- [ ] Check for any errors (should be none)

### 5. Verify Database Setup
- [ ] Run verification script:
  ```bash
  cd backend
  python database/verify_db.py
  ```
- [ ] Confirm output shows:
  - ✅ Connection successful
  - ✅ All 7 tables found
  - Warnings about manual checks (expected)

### 6. Manual Verification (Optional but Recommended)
In Supabase SQL Editor, run these queries:

- [ ] Check tables exist:
  ```sql
  SELECT table_name FROM information_schema.tables 
  WHERE table_schema = 'public' ORDER BY table_name;
  ```
  Expected: 7 tables

- [ ] Check RLS enabled:
  ```sql
  SELECT tablename, rowsecurity FROM pg_tables 
  WHERE schemaname = 'public';
  ```
  Expected: All tables have `rowsecurity = true`

- [ ] Check indexes:
  ```sql
  SELECT tablename, indexname FROM pg_indexes 
  WHERE schemaname = 'public' ORDER BY tablename;
  ```
  Expected: 20+ indexes

- [ ] Check policies:
  ```sql
  SELECT tablename, policyname FROM pg_policies 
  WHERE schemaname = 'public' ORDER BY tablename;
  ```
  Expected: 15+ RLS policies

### 7. Test Database Connection
- [ ] Test import in Python:
  ```bash
  cd backend
  python -c "from app.db.supabase import DatabaseService; print('✅ Success')"
  ```
- [ ] Should see: `✅ Success`

## Troubleshooting

### "SUPABASE_URL not set"
**Solution**: Check `.env` file exists in `backend/` directory and contains correct values

### "Connection failed"
**Solutions**:
1. Verify SUPABASE_URL format: `https://xxxxx.supabase.co`
2. Verify SUPABASE_KEY is the anon public key (not service_role)
3. Check internet connection
4. Verify Supabase project is active (not paused)

### "Table does not exist"
**Solution**: Re-run schema.sql in Supabase SQL Editor

### Schema execution shows errors
**Solutions**:
1. If "already exists" errors: Tables already created, safe to ignore
2. If syntax errors: Copy schema.sql again, ensure no truncation
3. If permission errors: Using correct key (anon public, not service_role)

## Success Criteria

✅ All checkboxes above completed  
✅ Verification script passes  
✅ Manual SQL queries return expected results  
✅ No errors in any step  

## Next Steps

After completing this checklist:
1. ✅ Database is ready for use
2. ➡️ Proceed to Task 1.3: Implement authentication
3. ➡️ Or Task 2.1: Create business onboarding endpoints

## Support

- **Quick Start**: See `QUICKSTART.md` for 5-minute guide
- **Full Documentation**: See `README.md` for comprehensive guide
- **Completion Report**: See `SETUP_COMPLETE.md` for technical details

---

**Estimated Time**: 10 minutes  
**Difficulty**: Easy (mostly copy-paste)  
**Last Updated**: 2024-12-13
