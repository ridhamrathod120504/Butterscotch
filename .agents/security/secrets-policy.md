# Secrets Policy  [static]

## Never
- Put secrets in source code, tests, fixtures, comments, logs, commit messages, screenshots, issues, chat, or any `.agents/` file.
- Commit `.env`, private keys, service-account JSON, tokens, or database dumps.
- Echo a secret value back to the user or into a terminal log. Refer to secrets by variable name only.

## Always
- Load secrets from environment variables or a secrets manager. Document **names only** in `PROJECT.md` section 3 and in `.env.example` (with fake placeholder values).
- Keep `.env*` (except `.env.example`) in `.gitignore` *before* creating any `.env` file.
- Use different secrets per environment (dev/staging/prod). Prefer short-lived and least-privilege credentials.
- Scan before committing: check `git diff --staged` for key-like strings (`AKIA`, `sk-`, `ghp_`, `-----BEGIN`, long base64/hex).

## If a secret leaks (or might have)
1. Stop and tell the user immediately.
2. **Rotate/revoke it first** - removing it from git history is not enough.
3. Remove from code and history if needed (with the user's approval), check access logs for misuse.
4. Log it in `mistakes/MISTAKES.md` with a prevention rule (without writing the secret).
