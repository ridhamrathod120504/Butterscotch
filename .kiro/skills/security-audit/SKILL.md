---
name: security-audit
description: Audit code, a feature, or the whole project for security issues. Use when the user asks for a security review or audit, "is this safe", pentest-style checks, before a release, or when touching auth, payments, user data, file uploads, secrets, or third-party integrations. Covers OWASP-style review, secrets scan, dependency audit, and threat model updates.
---

# Security Audit

## Steps
1. **Scope.** What is being audited (file, feature, whole repo)? Read `security/threat-model.md` and `PROJECT.md` to learn assets and entry points.
2. **Map the attack surface.** List entry points (routes, forms, webhooks, CLI, file inputs, env), data stores, privileged actions, third-party calls.
3. **Walk the checklist:** `security/SECURITY.md` rules and `security/owasp-checklist.md`. For each entry point ask: who can call this, what input do they control, what can go wrong.
4. **Secrets scan.** Search the repo and `git log` for key-like strings and committed `.env` files (see `security/secrets-policy.md`). Never print the secret values in your report; cite file and line only.
5. **Dependencies.** Run the ecosystem audit command and review results (`security/dependency-policy.md`).
6. **Configuration.** Debug flags, CORS, headers, cookie flags, default credentials, error verbosity, permissions.
7. **Report** findings, then **update** `security/threat-model.md`.

## Report format
For each finding: **ID, severity (Critical/High/Medium/Low/Info), location (`file:line`), what's wrong, how it could be exploited (one or two sentences), recommended fix.** Order by severity. Finish with a short summary and what you did *not* check.

## Rules
- Report only issues you verified in the code or config; label guesses as "possible".
- Do not exploit anything against live systems or third parties. Static review and local tests only.
- Fix Critical/High issues only after the user agrees on the approach; log fixed issues in `tracking/bugs.md` and lessons in `mistakes/MISTAKES.md`.
