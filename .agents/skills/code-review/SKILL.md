---
name: code-review
description: Review code changes (a diff, PR, branch, or files) for correctness, security, performance, readability, and test coverage. Use when the user says review, check my code, look at this PR, is this OK, or before finishing any non-trivial change, even if they don't say "review".
---

# Code Review

## Process
1. State in one line what the change is meant to do (from the task, PR text, or `PROJECT.md`). If unclear, ask.
2. Read the entire diff before commenting. Open surrounding code when context matters.
3. Check in this order: **correctness** -> **security** (`security/SECURITY.md`, `security/owasp-checklist.md`) -> **data/migrations** -> **error handling** -> **performance** -> **tests** -> **readability and conventions** (`core/conventions.md`) -> **docs**.
4. Compare against `mistakes/anti-patterns.md` and the latest entries in `mistakes/MISTAKES.md`.

## What to look for
- Logic errors, off-by-one, null/empty/concurrent cases, race conditions, wrong assumptions.
- Unvalidated input, missing authz checks, secrets, injection, unsafe deserialization.
- N+1 queries, unbounded loops/queries, missing indexes, blocking calls in hot paths.
- Swallowed errors, missing timeouts/retries, partial failure states.
- Missing or weak tests; tests that don't assert anything meaningful.
- Dead code, duplication, unclear names, unrelated changes mixed in.

## Output format
**Verdict:** Approve / Approve with nits / Changes requested
**Blockers** (must fix): `file:line` - problem - why it matters - suggested fix
**Should fix:** same format
**Nits / suggestions:** brief
**Missing tests:** list
**Good things:** one or two specifics

## Rules
- Be specific and cite `file:line`. Propose the fix, not just the complaint.
- Don't nitpick what the linter/formatter handles. Separate facts from opinions.
- If the review finds an avoidable error of yours, log it in `mistakes/MISTAKES.md`.
