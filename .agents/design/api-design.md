# API Design Standards  [static defaults; project endpoints at the bottom]

## Principles
- Resource-oriented URLs with plural nouns: `/users/{id}/orders`. Verbs live in the HTTP method, not the path.
- Methods: `GET` read (safe, cacheable), `POST` create/actions, `PUT` replace, `PATCH` partial update, `DELETE` remove. `GET` never changes state.
- Idempotent writes where possible; support an `Idempotency-Key` for payments and other unsafe retries.
- Version from day one (`/v1/...` or a header). Never break a published version.

## Status codes
`200` OK, `201` created (+ `Location`), `204` no content, `400` malformed, `401` unauthenticated, `403` forbidden, `404` not found, `409` conflict, `422` validation failed, `429` rate limited, `500` server error. Don't return `200` with an error body.

## Error format (consistent everywhere)
```json
{ "error": { "code": "VALIDATION_FAILED", "message": "Human readable summary", "details": [{ "field": "email", "issue": "invalid format" }], "requestId": "abc123" } }
```
No stack traces or internals in responses.

## Lists
- Always paginate (cursor preferred; `limit` with a sane max). Return `nextCursor` or total as appropriate.
- Support filtering and sorting via query params with an allow-list of fields.

## Requests and responses
- JSON, `camelCase` (or the project's chosen style - stay consistent). ISO 8601 UTC timestamps. IDs are strings.
- Validate every input with a schema. Reject unknown fields where sensible.
- Never expose internal IDs, password hashes, or fields the caller shouldn't see; use explicit response DTOs.

## Security and operations
- Authn/authz on every endpoint (see `security/SECURITY.md`). Rate limit. Set request size and timeout limits.
- Document with OpenAPI. Keep docs and code in sync. Include a request ID in logs and error responses.

## Project endpoints
| Method | Path | Auth | Purpose |
| ------ | ---- | ---- | ------- |
| TBD | TBD | TBD | TBD |
