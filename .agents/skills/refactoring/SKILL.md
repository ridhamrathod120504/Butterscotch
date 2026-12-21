---
name: refactoring
description: Safely restructure or clean up code without changing behavior. Use when the user asks to refactor, clean up, simplify, reduce duplication, rename, split a large file or function, or improve structure or readability, or when code smells block a feature.
---

# Refactoring

Refactoring changes structure, never behavior.

## Steps
1. **Define the goal and scope** in one sentence. Touch only what serves it.
2. **Safety net first.** Make sure tests cover the behavior. If they don't, add characterization tests (capture current behavior) before changing anything. Run them: all green.
3. **Small steps.** One transformation at a time (rename, extract function, inline, move, split, replace conditional with polymorphism, remove duplication). Run tests after each step.
4. **No behavior changes, no features, no formatting churn** in the same change. Found a bug? Note it in `tracking/bugs.md` and fix it separately.
5. **Keep public interfaces stable** unless the task is to change them; if changing, update all callers and docs.
6. **Verify:** tests and build pass; diff shows only structural changes; performance not degraded.
7. **Commit separately** from feature work (`refactor(scope): ...`). Record non-obvious design decisions in `memory/decisions.md` and update `design/architecture.md` if structure changed.

## Rules
- If tests are red at the start, stop and say so; don't refactor on red.
- Ask first for large cross-cutting moves (many files, renamed public APIs).
