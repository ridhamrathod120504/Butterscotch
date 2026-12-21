---
name: deploy-checklist
description: Pre-deployment and post-deployment verification. Use when the user says deploy, release, ship, go live, push to production, publish, or cut a version; or when a change includes migrations, config or env changes, or feature flags. Confirms CI, tests, secrets, migrations, rollback plan, and monitoring before going out.
---

# Deploy Checklist

Deploys need explicit user approval (`security/agent-permissions.md`). Present this checklist with results, then ask for the go-ahead.

## Pre-deploy
- [ ] Scope: list what's going out (commits since last release); changelog updated (`tracking/CHANGELOG.md`)
- [ ] CI green; full tests, lint, type check, and build pass locally or in CI
- [ ] Dependency audit reviewed; no unresolved high/critical issues (`security/dependency-policy.md`)
- [ ] No secrets in the diff; required env vars exist in the target environment (names from `PROJECT.md`)
- [ ] Database migrations reviewed: backward compatible, tested on a copy, reversible or with a restore plan; deploy order is safe (expand -> migrate -> contract)
- [ ] Feature flags / config set correctly for the target environment
- [ ] Security-sensitive changes reviewed (`security/owasp-checklist.md`)
- [ ] **Rollback plan written:** how to revert code, data, and config; who decides; time to rollback
- [ ] Monitoring/alerts in place for the changed area; know which dashboards and logs to watch

## Deploy
- Prefer small, frequent releases. Deploy off-peak for risky changes. Use staged/canary rollout if available.

## Post-deploy (first 15-30 minutes)
- [ ] Smoke test critical paths (login, core action, payment if any)
- [ ] Check error rate, latency, logs, and alerts against baseline
- [ ] Confirm migrations applied; confirm the new version is live
- [ ] Decide: keep or roll back. If rolling back, follow `incident-response`.
- [ ] Tag the release; update `tracking/progress-log.md` and `PROJECT.md` status

## Rules
- Never deploy on red CI, and never use `--no-verify` or skip checks to ship.
- Never run production data operations from a dev session without explicit approval.
