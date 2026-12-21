# Project bootstrap

This project uses a shared agent brain in `.agents/`. At the start of every session, automatically (never wait to be told):

1. Read `.agents/AGENTS.md` - the operating manual: how to work, what to read when, what to keep updated.
2. Read `.agents/PROJECT.md` - the single source of truth for this project (brief, stack, status, next steps).

If the contents of those two files are already visible in your context, don't re-read them.
Everything else in `.agents/` is read on demand using the routing table in `.agents/AGENTS.md`.
