<!-- agents-kit: project brain v1 -->
# PROJECT.md - Single Source of Truth

> **Status:** ACTIVE
> **Last updated:** 2026-12-26 (by Antigravity)
> Status values: `NEW` -> `ACTIVE` -> `MAINTENANCE` -> `ARCHIVED`

**How this file works**
- **You (human):** write anything you know in **Section 0**. Rough and messy is fine: ideas, goals, links, references, deadlines, "I want it to feel like X".
- **Agent:** on first run, structures Section 0 into Sections 1-3, sets Status to `ACTIVE`, and from then on keeps Sections 4-6 current as the work happens. The agent never deletes Section 0.
- You can edit any section at any time. If you change scope here, the agent follows this file.

---

## 0. Raw brief (human writes here)
<!--
Dump everything. Example prompts to yourself:
- What are we building and for whom?
- Why does it matter? What should it feel like?
- Must-have features? Things to avoid?
- Tech preferences / existing code / deadline / budget?
- Links, references, competitors, screenshots (describe them).
-->


---

## 1. What we're building
- **Name:** Freedom AI - Lead Gen SaaS
- **One-liner:** AI-powered business onboarding, enrichment, lead generation, and CRM platform for Indian businesses.
- **Problem / why now:** Replaces 4-5 manual workers with automated multi-source scraping, LLM enrichment, and pipeline tracking.
- **Target users:** Indian businesses (small to enterprise).
- **Success looks like (measurable):** End-to-end live flow working: auth -> business onboarding + LLM enrichment -> lead generation -> CRM list/detail/bulk/CSV export, with uptime monitoring.
- **Non-goals (NOT building):** Step 3 outreach (voice/email/WhatsApp) until beta validation.

## 2. Scope
### Must-have (MVP)
- [x] Phase 1-3: Auth, workspaces, business onboarding + LLM enrichment, lead generation engine, CRM list/detail/bulk/CSV export
- [x] Phase 4: Docker, logging, monitoring, CORS & RLS fixes
- [ ] Live verification: Supabase Auth config, login, business creation + LLM enrichment, lead gen + CRM, UptimeRobot monitor

### Should-have
- [ ] Post-MVP monitoring & error tracking polish

### Later / ideas
- Step 3: Automated outreach (AI voice calls, emails, WhatsApp)

## 3. Tech & environment
- **Stack:** Next.js 16 / React 19 / TypeScript / Tailwind CSS (frontend); Python 3.12 / FastAPI / Celery / Playwright / BeautifulSoup (backend); Supabase Postgres + Auth; Upstash Redis; OpenAI-compatible LLM (`OPENAI_BASE_URL` / `OPENAI_MODEL`).
- **Hosting / infra:** Netlify (`butterscotch-20w2`, `https://butterscotch-20w2.netlify.app`), Render (`srv-dckmairtqb8s73f40810`, `https://butterscotch-2ds8.onrender.com`), Supabase (`jpnqkegwzwipyjwqgyxe`), Upstash Redis (`rediss://`).
- **Key services / APIs:** Supabase Auth & Postgres, OpenAI/DeepSeek/Groq/Gemini via OpenAI SDK, Sentry, Slack webhook.
- **Repo layout (top level):** `frontend/`, `backend/`, `netlify.toml`, `docker-compose.yml`, `docker-compose.prod.yml`, `nginx.conf`, `.agents/`.
- **Commands:**
  - install: `cd frontend && npm install` / `cd backend && pip install -r requirements.txt`
  - dev: `cd frontend && npm run dev` / `cd backend && uvicorn app.main:app --reload`
  - test: TBD
  - lint: `cd frontend && npm run lint`
  - build: `cd frontend && npm run build`
  - deploy: Push to `main` (Netlify auto-deploys frontend; Render auto-deploys backend)
- **Env vars needed (names only, never values):** Frontend: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_SENTRY_DSN`. Backend (Render): `APP_NAME`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CORS_ORIGINS`, `DEBUG`, `ENVIRONMENT`, `FLOWER_PASSWORD`, `FLOWER_USER`, `JWT_ALGORITHM`, `JWT_EXPIRATION_MINUTES`, `JWT_SECRET_KEY`, `LOG_FILE`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `REDIS_URL`, `SENTRY_DSN`, `SLACK_WEBHOOK_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_URL`.
- **Constraints (budget, deadline, compliance, devices/browsers, performance):** Low-cost MVP; free-tier/low-cost LLM & hosting.
- **Assumptions the agent made (confirm or correct):** `ridhamrathod120504@gmail.com` is the owner test account; Supabase `service_role` needs explicit `GRANT`s on `public` tables.

---

## 4. Current status  *(agent-maintained)*
- **Phase:** Live deployment verification (post-Phase 4)
- **Working on now:** Fixing Supabase table grants, confirming user & disabling email confirmation, verifying live E2E flow.
- **Done recently:** Fixed CORS, sidebar routes, `workspace_members` RLS recursion, `DatabaseService` using `service_role` key (`93a013c`).
- **Blocked / waiting on:** `service_role` missing `SELECT`/`INSERT`/`UPDATE`/`DELETE` grants on `public` tables (discovered in Render logs).
- **Open questions:** Whether DeepSeek has credits or needs switch to Groq/Gemini.
- **Top risks:** LLM provider quota/credits; Render cold starts before UptimeRobot is added.

## 5. Next actions  *(agent-maintained; first item = do next)*
1. Grant `public` schema table/sequence privileges to `service_role` & `authenticated` in Supabase, and confirm `ridhamrathod120504@gmail.com`.
2. Disable "Confirm email" in Supabase Auth Email provider.
3. Log in at `https://butterscotch-20w2.netlify.app/login`, create a business at `/businesses/new`, and verify LLM enrichment + Render logs.
4. Test lead generation + CRM list/detail/bulk/CSV export, then add UptimeRobot 5-min ping on `https://butterscotch-2ds8.onrender.com/health`.

## 6. Pointers  *(agent-maintained)*
- Tasks: `.agents/tracking/TASKS.md`
- Roadmap: `.agents/tracking/roadmap.md`
- Decisions: `.agents/memory/decisions.md` (latest: -)
- Architecture: `.agents/design/architecture.md`
- Known bugs: `.agents/tracking/bugs.md`
- Mistakes to avoid: `.agents/mistakes/MISTAKES.md`
- Progress log: `.agents/tracking/progress-log.md`
