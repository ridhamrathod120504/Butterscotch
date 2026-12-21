# Conventions  [static]

Project-specific overrides go in the **Overrides** section at the bottom. Overrides win.

## Code
- Match the existing style of the file and project before applying anything here.
- Names describe intent: `getActiveUsers`, not `getData`. No single-letter names outside tiny loops.
- Functions do one thing. If you need "and" to describe it, split it.
- Prefer early returns over deep nesting. Keep functions short enough to read without scrolling.
- No dead code, no commented-out code, no stray `console.log`/`print` debugging left behind.
- Comments explain *why*, not *what*. Delete comments the code already says.
- Handle errors explicitly. Never swallow an exception silently; log with context or rethrow.
- No magic numbers or strings: use named constants or config.
- Validate at boundaries (user input, network, files, env). Trust internal typed data.
- Prefer immutability and pure functions where practical.
- Don't add a dependency for something small. See `security/dependency-policy.md`.

## Files and structure
- One concept per file. Group by feature/domain before grouping by technical type when the project grows.
- Keep config, secrets, and code separate. Config via environment variables.
- Don't reformat or rename unrelated code in the same change.

## Tests
- Test names describe behavior: `rejects expired tokens`, not `test1`.
- Every bug fix gets a regression test. Every new behavior gets a test.
- Tests are deterministic: no real network, no real clock, no shared state.

## Git
- Branches: `feat/<short-name>`, `fix/<short-name>`, `chore/<short-name>`, `docs/<short-name>`.
- Commits follow Conventional Commits: `type(scope): summary` in imperative mood, max ~72 chars.
  Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `style`, `build`, `ci`, `chore`, `revert`.
- One logical change per commit. Body explains why when it isn't obvious.
- Never commit secrets, build output, or large binaries. Never rewrite shared history.

## Overrides (this project)
- none yet
