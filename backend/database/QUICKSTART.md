# Database Setup - Quick Start Guide

This is a condensed guide to get your database running in 5 minutes.

## 1. Create Supabase Project (2 minutes)

1. Go to [supabase.com](https://app.supabase.com)
2. Click "New Project"
3. Enter:
   - Name: `ai-lead-gen`
   - Password: (generate and save!)
   - Region: Asia South (Mumbai) or closest
4. Click "Create project" and wait ~2 minutes

## 2. Get API Keys (1 minute)

1. In Supabase Dashboard, go to **Settings** → **API**
2. Copy these two values:

```bash
Project URL: https://xxxxx.supabase.co
anon public key: eyJ...
```

3. Update your `.env` file:

```bash
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=eyJ...your-anon-key...
```

## 3. Execute Schema (2 minutes)

1. In Supabase Dashboard, go to **SQL Editor**
2. Click "New query"
3. Copy ALL content from `schema.sql`
4. Paste in editor
5. Click "Run" (or Ctrl+Enter)
6. Wait for "Success" message

## 4. Verify Setup

Run verification script:

```bash
# From backend directory
python database/verify_db.py
```

Expected output:
```
✅ Connection successful
✅ All tables exist
⚠️  Manual checks recommended (see output)
```

## 5. Test Connection

```bash
# Test in Python
cd app
python -c "from db.supabase import supabase; print('✅ Connected!' if supabase else '❌ Failed')"
```

## Done! 🎉

Your database is ready. Next steps:

1. Start backend: `uvicorn app.main:app --reload`
2. Test API: http://localhost:8000/docs
3. Implement business onboarding

## Common Issues

### "SUPABASE_URL not set"
→ Check `.env` file exists and has correct values

### "Connection failed"
→ Verify SUPABASE_URL and SUPABASE_KEY are correct

### "Table does not exist"
→ Run schema.sql again in Supabase SQL Editor

### "Permission denied"
→ Using service_role key instead of anon key?

## Need Help?

See full documentation: `README.md`
