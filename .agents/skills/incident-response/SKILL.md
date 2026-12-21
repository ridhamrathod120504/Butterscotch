---
name: incident-response
description: Handle a production incident or outage: triage, mitigate, communicate, find root cause, and write a blameless postmortem. Use when the user says production is down, site is broken, outage, users are affected, urgent, data loss, security breach, leaked secret, or asks for a postmortem.
---

# Incident Response

**Mitigate first, diagnose second.** Restore service before finding the perfect fix.

## 1. Triage (first minutes)
- What is broken, for whom, since when? Is data or security at risk?
- Severity: **SEV1** (outage, data loss, or breach) / **SEV2** (major feature degraded) / **SEV3** (minor, workaround exists).
- Check recent changes first: last deploy, config change, dependency update, expiring cert/credential, traffic spike.

## 2. Mitigate
- Prefer the fastest safe action: roll back, disable a feature flag, scale up, fail over, block bad traffic.
- Any production action needs the user's explicit approval (`security/agent-permissions.md`).
- Suspected leaked secret: rotate it first (`security/secrets-policy.md`). Suspected breach: preserve logs, limit access, tell the user to involve the right people.

## 3. Communicate
Draft a short status update: **what's happening, impact, what we're doing, next update time.** Update every 30 minutes for SEV1/SEV2, plain language, no speculation.

## 4. Diagnose
Use the `debugging` skill. Keep a running timeline of observations and actions with timestamps.

## 5. Resolve and verify
Confirm metrics are back to baseline and the user-visible symptom is gone. Keep monitoring for a while.

## 6. Postmortem (within a few days)
Fill `templates/postmortem.md`: timeline, root cause (5 whys), what worked, what didn't, and **action items** (prevent / detect / mitigate). Blameless: systems and process, not people.
Then log lessons in `mistakes/MISTAKES.md` and `memory/learnings.md`; promote repeat patterns to `mistakes/anti-patterns.md`; add action items to `tracking/TASKS.md`.
