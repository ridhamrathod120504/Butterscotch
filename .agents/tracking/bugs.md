# Bugs

Newest first. Use `templates/bug-report.md` for non-trivial ones. Severity: S1 (broken/security/data loss) / S2 (major) / S3 (minor) / S4 (cosmetic).
Format: `ID | Severity | Status (open/fixing/fixed/wontfix) | Summary | Repro | Cause/Fix | Date`

## Open
- (none)

## Fixed (newest first)
- BUG-014 | S1 | fixed | `playwright install-deps chromium` failed silently in Docker because `/var/lib/apt/lists/*` was deleted earlier | Run Google Maps scraper on Render | Run `apt-get update && playwright install chromium && playwright install-deps chromium` before cleaning `apt` lists | 2026-12-26
- BUG-013 | S1 | fixed | Playwright Chromium installed under `/root/.cache/ms-playwright` while container runs as `appuser`, causing Google Maps scraper to fail | Run `scrape_leads` on Render | Set `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright` in `backend/Dockerfile` | 2026-12-26
- BUG-012 | S1 | fixed | Celery worker drops `scrape_leads` as unregistered task (`scraping_tasks` missing from `app/tasks/__init__.py` & `celery_app.py` `include`) | Start lead generation | Imported `scrape_leads` in `app/tasks/__init__.py` and added `include=[...]` in `celery_app.py` | 2026-12-26
- BUG-011 | S1 | fixed | `POST /api/v1/leads/generate` returns 503 (`PGRST204`: missing `target_count` and `settings_snapshot` columns on `lead_generation_batches`) | Start lead generation | Applied Supabase migration `add_batch_target_count_and_settings_snapshot` and reloaded schema cache | 2026-12-26
- BUG-010 | S1 | fixed | Follow-up submission crashes 500 (`PGRST204`: missing `follow_up_completed` column on `businesses`) | Submit follow-up answers | Applied Supabase migration `add_business_follow_up_completed` and reloaded schema cache | 2026-12-26
- BUG-009 | S1 | fixed | `api.ts` has no request timeout and dashboard/detail pages don't poll during `enriching`, leaving users stuck on loading screens | Cold start or Redis pub/sub drop | Added 30s `AbortController` timeout in `api.ts` and 5s enrichment polling in `DashboardView` & `BusinessDetailView` | 2026-12-26
- BUG-008 | S1 | fixed | Switching accounts leaves previous user's `workspace-storage` and `business_onboarding_draft` in `localStorage` (403s & wrong businesses) | Logout/login as another user | Cleared session caches on `setAuth` user change & `clearAuth`; scoped `businesses/page.tsx` & `leads/page.tsx` to `currentWorkspace` | 2026-06-26
- BUG-007 | S2 | fixed | `BusinessDetailView.tsx` crashes with `primary_offerings.map is not a function` while `enrichment_status === "enriching"` | Redirect to `/businesses/[id]` immediately after create | Coerced string `primary_offerings` to array before `.map()` | 2026-12-26
- BUG-006 | S1 | fixed | `enrichment_tasks.py` writes `pending_followup` which violates `businesses_enrichment_status_check` (`23514`) | Create business & run Celery enrichment | Changed `pending_followup` to `needs_followup` in `enrichment_tasks.py` and added `completed`/`failed` handling in `BusinessDetailView.tsx` | 2026-12-26
- BUG-005 | S1 | fixed | `/businesses/[id]` shows "Business not found." despite `GET /api/v1/businesses/{id}` returning 200 | Visit `/businesses/[id]` | Unwrap `data.business` only if present (`"business" in data ? data.business : data`) | 2026-12-26
- BUG-004 | S1 | fixed | `POST /api/v1/businesses/` returns 503 (`PGRST204`: missing `additional_context` / `document_urls` columns on `businesses`) | Submit `/businesses/new` | Applied Supabase migration `add_business_additional_context_and_document_urls` and reloaded PostgREST schema cache | 2026-12-26
- BUG-003 | S2 | fixed | Dashboard calls non-existent `/api/v1/leads/stats` (404) and `/api/v1/leads/batches?workspace_id=...` (422) | Visit `/dashboard` | Fetch `/api/v1/businesses/` first, then query `/api/v1/leads` and `/api/v1/leads/batches` with `business_id` | 2026-12-26
- BUG-002 | S1 | fixed | `/businesses/new` wizard skips Step 4 and never POSTs to `/api/v1/businesses/` | Fill Steps 1-3 and click Next | Wired `api.post('/api/v1/businesses/')`, added `key` on Next/Submit buttons, fixed `localStorage` SSR hydration (#418) | 2026-12-26
- BUG-001 | S1 | fixed | Supabase `service_role` gets `42501 permission denied for table workspace_members` | Call `GET /api/v1/businesses/` | Granted `ALL` on `public` tables/sequences to `service_role` and DML to `authenticated` | 2026-12-26
