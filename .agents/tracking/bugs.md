# Bugs

Newest first. Use `templates/bug-report.md` for non-trivial ones. Severity: S1 (broken/security/data loss) / S2 (major) / S3 (minor) / S4 (cosmetic).
Format: `ID | Severity | Status (open/fixing/fixed/wontfix) | Summary | Repro | Cause/Fix | Date`

## Open
- (none)

## Fixed (newest first)
- BUG-003 | S2 | fixed | Dashboard calls non-existent `/api/v1/leads/stats` (404) and `/api/v1/leads/batches?workspace_id=...` (422) | Visit `/dashboard` | Fetch `/api/v1/businesses/` first, then query `/api/v1/leads` and `/api/v1/leads/batches` with `business_id` | 2026-12-26
- BUG-002 | S1 | fixed | `/businesses/new` wizard skips Step 4 and never POSTs to `/api/v1/businesses/` | Fill Steps 1-3 and click Next | Wired `api.post('/api/v1/businesses/')`, added `key` on Next/Submit buttons, fixed `localStorage` SSR hydration (#418) | 2026-12-26
- BUG-001 | S1 | fixed | Supabase `service_role` gets `42501 permission denied for table workspace_members` | Call `GET /api/v1/businesses/` | Granted `ALL` on `public` tables/sequences to `service_role` and DML to `authenticated` | 2026-12-26
