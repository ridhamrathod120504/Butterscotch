---
name: testing
description: Design and write tests, a test plan, or improve coverage. Use when the user asks to add tests, write unit/integration/e2e tests, test a feature, check coverage, fix flaky tests, or decide how to test something. Also use after implementing any feature or bug fix.
---

# Testing

## Choose the level (favor many fast tests, fewer slow ones)
- **Unit:** pure logic, edge cases, validation. Fast, isolated.
- **Integration:** modules together, DB/API boundaries, auth rules.
- **End-to-end:** a few critical user journeys only.
- Use `PROJECT.md` section 3 for the test command and framework; follow existing test style.

## What to cover
- Happy path, then edges: empty, null, boundary values, invalid input, large input, duplicates, concurrency, time zones/dates.
- Failure paths: network errors, timeouts, permission denied, bad data from third parties.
- Security-relevant behavior: authz denied for wrong user, input rejected.
- Every fixed bug gets a regression test that fails without the fix.

## How to write them
- Arrange / Act / Assert. One behavior per test. Names state the behavior: `returns 403 when user is not the owner`.
- Deterministic: freeze time, seed randomness, no real network; use fakes for external services. Don't mock the thing under test; don't over-mock internals.
- Assert outcomes, not implementation details. Tests should survive refactors.
- Keep fixtures small and local; avoid shared mutable state between tests.

## Flaky tests
Find the cause (timing, order dependence, shared state, real network). Fix it; don't add blind retries or sleeps. Log the cause in `memory/learnings.md`.

## Before finishing
Run the relevant tests and then the full suite. Report what ran and the result. Don't claim coverage numbers you did not measure.
