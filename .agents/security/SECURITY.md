# Security Rules  [static]

Read before touching auth, user input, APIs, data storage, files, network, shell, or secrets.

## Principles
1. **Never trust input.** Validate type, length, range, and format at every boundary (HTTP, CLI, files, env, webhooks, third-party APIs). Allow-list over deny-list.
2. **Enforce on the server.** Authentication and authorization checked on every request, server-side. Client checks are UX only.
3. **Least privilege.** Minimal DB roles, API scopes, IAM permissions, file permissions, and token lifetimes.
4. **Secure by default.** New endpoints are authenticated and deny-by-default; opening access is an explicit decision.
5. **Defense in depth.** Assume one control will fail; have another behind it.
6. **Fail closed, fail quietly.** On error deny access; return generic messages to users, details only to logs.

## Concrete rules
- **Injection:** parameterized queries / ORM bindings only. No string-built SQL, shell commands, or HTML. Avoid `eval`, dynamic `exec`, unsafe deserialization.
- **Output encoding:** escape on output for the context (HTML, attribute, URL, JS). No `innerHTML`/`dangerouslySetInnerHTML` with untrusted data.
- **Authentication:** hash passwords with argon2id or bcrypt (never MD5/SHA1/plain). Rate-limit and lock out brute force. Prefer a proven auth provider/library over rolling your own.
- **Sessions/tokens:** `HttpOnly`, `Secure`, `SameSite` cookies; short-lived access tokens; rotate and revoke refresh tokens; validate JWT signature, `exp`, `aud`, `iss`; never put secrets or PII in JWT payloads.
- **Authorization:** check ownership/role on every object access (prevent IDOR). Never trust client-supplied user IDs or roles.
- **CSRF/CORS:** CSRF protection for cookie-authenticated state changes. CORS allow-list of exact origins; never `*` with credentials.
- **Transport:** HTTPS everywhere; HSTS; no mixed content.
- **Headers:** set CSP, `X-Content-Type-Options`, `Referrer-Policy`, frame protections.
- **Uploads:** validate type by content, limit size, randomize names, store outside web root, scan if possible.
- **SSRF / URL fetching:** allow-list hosts; block internal/metadata IP ranges; set timeouts and size limits.
- **Data:** encrypt sensitive data at rest and in transit. Collect the minimum PII; never log passwords, tokens, full card numbers, or PII.
- **Errors/logging:** no stack traces or internals to clients. Log security events (login failures, permission denials) without sensitive data.
- **Rate limiting:** on login, signup, password reset, search, and any expensive or public endpoint.
- **AI/LLM features (if any):** treat model output and retrieved content as untrusted input; never let it run privileged actions unchecked; guard against prompt injection; don't send secrets or unnecessary PII to models.

## When unsure
Choose the safer option, note the assumption in `memory/decisions.md`, and flag it to the user. Update `threat-model.md` when you add an entry point, data store, or integration.
