# Bugs

Newest first. Use `templates/bug-report.md` for non-trivial ones. Severity: S1 (broken/security/data loss) / S2 (major) / S3 (minor) / S4 (cosmetic).
Format: `ID | Severity | Status (open/fixing/fixed/wontfix) | Summary | Repro | Cause/Fix | Date`

## Open
- (none)

## Fixed (newest first)
- BUG-006 | S1 | fixed | `enrichment_tasks.py` writes `pending_followup` which violates `businesses_enrichment_status_check` (`23514`) | Create business & run Celery enrichment | Changed `pending_followup` to `needs_followup` in `enrichment_tasks.py` and added `completed`/`failed` handling in `BusinessDetailView.tsx` | 2026-12-26
- BUG-005 | S1 | fixed | `/businesses/[id]` shows "Business not found." despite `GET /api/v1/businesses/{id}` returning 200 | Visit `/businesses/[id]` | Unwrap `data.business` only if present (`"business" in data ? data.business : data`) | 2026-12-26
- BUG-004 | S1 | fixed | `POST /api/v1/businesses/` returns 503 (`PGRST204`: missing `additional_context` / `document_urls` columns on `businesses`) | Submit `/businesses/new` | Applied Supabase migration `add_business_additional_context_and_document_urls` and reloaded PostgREST schema cache | 2026-12-26
- BUG-003 | S2 | fixed | Dashboard calls non-existent `/api/v1/leads/stats` (404) and `/api/v1/leads/batches?workspace_id=...` (422) | Visit `/dashboard` | Fetch `/api/v1/businesses/` first, then query `/api/v1/leads` and `/api/v1/leads/batches` with `business_id` | 2026-12-26
- BUG-002 | S1 | fixed | `/businesses/new` wizard skips Step 4 and never POSTs to `/api/v1/businesses/` | Fill Steps 1-3 and click Next | Wired `api.post('/api/v1/businesses/')`, added `key` on Next/Submit buttons, fixed `localStorage` SSR hydration (#418) | 2026-12-26
- BUG-001 | S1 | fixed | Supabase `service_role` gets `42501 permission denied for table workspace_members` | Call `GET /api/v1/businesses/` | Granted `ALL` on `public` tables/sequences to `service_role` and DML to `authenticated` | 2026-12-26
