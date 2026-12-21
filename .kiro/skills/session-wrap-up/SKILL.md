---
name: session-wrap-up
description: End-of-session routine that syncs the project brain. Use when the user says done, wrap up, that's all, stop for today, save progress, or when a task or work chunk finishes. Updates tasks, PROJECT.md status and next actions, progress log, decisions, learnings, mistakes, bugs, and changelog so the next session starts with full context.
---

# Session Wrap-up

Do all of this quietly and briefly. The goal is that a brand-new session could resume with no chat history.

## Steps
1. **Tasks:** update `tracking/TASKS.md` (move finished to Done with a date, mark blocked, add new tasks discovered).
2. **PROJECT.md:** refresh Section 4 (phase, working on, done recently, blocked, open questions, risks), Section 5 (next actions, ordered), Section 6 pointers, and `Last updated`. If stack, commands, folders, or scope changed, update Sections 1-3 too.
3. **Progress log:** add a dated entry to `tracking/progress-log.md`: done, state of things (what works/what's broken), next.
4. **Capture knowledge** if it happened this session:
   - decisions -> `memory/decisions.md`
   - gotchas/patterns -> `memory/learnings.md`
   - user preferences -> `memory/preferences.md`
   - new terms -> `memory/glossary.md`
   - mistakes or corrections -> `mistakes/MISTAKES.md` (root cause + prevention rule); if repeated, propose promotion to `mistakes/anti-patterns.md`
   - bugs -> `tracking/bugs.md`; shipped user-visible changes -> `tracking/CHANGELOG.md`
5. **Index:** make `memory/MEMORY.md` reflect any new entries.
6. **Health check:** uncommitted work? failing tests? stray debug code? Mention anything left in a risky state.
7. **Report in 3-5 lines:** what was done, what's next, anything needing the user's attention.
8. If any file under `.agents/skills/` changed, remind the user to run the Kiro sync script (`.agents/scripts/sync-kiro.sh` or `.ps1`).
