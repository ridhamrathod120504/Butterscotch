# Anti-patterns  [shared - grows from real mistakes]

Never do these. Add new ones only after the user agrees (usually promoted from `MISTAKES.md`).

## Honesty and verification
- Never claim something works, passes, or is done without running it. If you couldn't run it, say so.
- Never guess an API, flag, or config key. Check the docs, the installed version, or the source.
- Never make a failing test pass by weakening, skipping, or deleting it, unless the test itself is wrong and you say so.

## Safety
- Never commit secrets, tokens, `.env` files, or private keys. Never print them in logs or chat.
- Never run destructive commands (`rm -rf`, `DROP`, `git reset --hard`, force-push) without explicit approval.
- Never disable security controls (auth checks, TLS verification, CORS, CSRF) to "get it working".
- Never build SQL/shell/HTML by string concatenation with user input.
- Never trust client-side validation or client-supplied IDs/roles; enforce on the server.

## Scope and change hygiene
- Never mix unrelated changes (refactor + feature + formatting) in one change.
- Never mass-reformat or rename files you were not asked to touch.
- Never hand-edit generated files or lockfiles; regenerate them with the tool.
- Never add a dependency for a few lines of code, or add one without checking `security/dependency-policy.md`.
- Never leave debug prints, TODOs without a task, or commented-out code behind.

## Code quality
- Never swallow errors (`catch {}`), or return success on failure.
- Never write unbounded queries, loops, or fetches (no limit, no pagination, no timeout).
- Never hardcode environment-specific values (URLs, ports, paths, credentials).
- Never ship UI with only the happy state: handle loading, empty, and error.

## Process
- Never skip reading `PROJECT.md` before starting. Never leave the brain stale after real progress.
- Never ask the user something the repo or `PROJECT.md` already answers.
