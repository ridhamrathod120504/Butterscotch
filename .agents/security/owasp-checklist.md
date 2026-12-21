# OWASP-style Review Checklist  [static]

Based on the OWASP Top 10 risk categories, plus supply-chain and error-handling items that newer editions emphasize.
Check the current list at https://owasp.org/Top10 when doing a formal audit. Mark each: OK / Issue / N/A.

- [ ] **Broken access control** - every route/object checks identity and ownership server-side; no IDOR; deny by default; admin routes protected; CORS tight.
- [ ] **Cryptographic failures** - TLS everywhere; strong password hashing; no weak algorithms; sensitive data encrypted at rest; keys not in code.
- [ ] **Injection** - parameterized queries; no string-built shell/SQL/HTML/NoSQL operators; safe template rendering; input validated.
- [ ] **Insecure design** - threat model exists and is current; abuse cases considered; rate limits and business-logic limits in place.
- [ ] **Security misconfiguration** - no default creds; debug off in prod; minimal permissions; security headers; no verbose errors; unused features off.
- [ ] **Vulnerable & outdated components / supply chain** - lockfile committed; `audit` clean or triaged; pinned versions; trusted sources; no abandoned packages.
- [ ] **Identification & authentication failures** - brute-force protection; MFA where warranted; secure reset flow; session rotation on login; secure cookie flags.
- [ ] **Software & data integrity failures** - verified updates/artifacts; CI/CD protected; no unsafe deserialization; signed/checked third-party scripts.
- [ ] **Logging & monitoring failures** - auth and access failures logged; no secrets/PII in logs; alerts on anomalies; logs tamper-resistant.
- [ ] **SSRF** - outbound URL fetches allow-listed; internal ranges blocked.
- [ ] **Exceptional-condition handling** - errors fail closed; no partial-state corruption; timeouts, retries with limits; resources released.
