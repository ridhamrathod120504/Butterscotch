---
name: documentation
description: Write or update technical documentation such as README, setup guides, API docs, architecture docs, runbooks, onboarding guides, and code comments. Use when the user says document this, write docs, create a README, explain how it works for others, or after features change how the project is set up or used.
---

# Documentation

## Principles
- Know the audience (new developer, user, operator) and the question they arrive with. Lead with that answer.
- Docs must be **accurate**: run the commands you write down. Out-of-date docs are worse than none.
- Prefer short, scannable structure: purpose, quick start, examples, reference, troubleshooting.

## README essentials
What it is (one line) -> why it exists -> quick start (copy-pasteable, tested) -> configuration (env var **names** only) -> usage examples -> project structure -> how to test -> how to contribute/deploy -> license.

## Other doc types
- **API docs:** every endpoint with method, path, auth, request, response, errors, example; prefer generating from OpenAPI. Follow `design/api-design.md`.
- **Architecture:** keep `design/architecture.md` current; use a diagram.
- **Decisions:** ADRs via `templates/adr.md` in `memory/decisions.md`.
- **Runbooks:** trigger/symptom -> checks -> actions -> rollback -> who to contact.
- **Code comments:** explain *why* and non-obvious constraints; don't restate the code.

## Rules
- Keep docs next to the code they describe. Update docs in the same change as the code.
- Never include secrets or real credentials in examples; use placeholders.
- After writing, update `PROJECT.md` section 6 pointers if you added a major doc.
