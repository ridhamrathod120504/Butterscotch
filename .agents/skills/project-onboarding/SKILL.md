---
name: project-onboarding
description: First-run setup for a new project. Use whenever PROJECT.md has Status NEW, or the user pastes an idea, brief, PRD, or notes, or says "new project", "let's start", "set this up", "here's what I want to build". Turns the raw brief into a structured PROJECT.md and seeds tasks, roadmap, architecture, design system, and threat model. Use it even if the user doesn't say "onboarding".
---

# Project Onboarding

Goal: convert the human's raw notes into a working plan, then hand control back quickly. Do not over-interview.

## Steps
1. **Gather input.** Read `PROJECT.md` Section 0. Also read any file the user pointed to (brief, PRD, notes, README) and scan the repo (`package.json`, `pyproject.toml`, folders, existing code) to learn the stack and commands.
2. **Fill Sections 1-3 of `PROJECT.md`** with what is known. Write `TBD` for unknowns. Never invent requirements. Put your assumptions in the "Assumptions" line of Section 3.
3. **Ask at most 5 questions, in one message**, only about things that change architecture or scope (platform/devices, users and auth, data and integrations, deadline/budget, existing code). Everything else: assume, record in `memory/decisions.md` with status `assumed`, and continue. If the user is unavailable, proceed on assumptions.
4. **Propose the stack** if none is set (2 options max with a recommendation and why). After the user confirms, record it as an ADR using `templates/adr.md` in `memory/decisions.md`.
5. **Seed the brain**:
   - `tracking/TASKS.md`: MVP broken into small tasks (about a day or less each) with "done when" lines; mark the first as next.
   - `tracking/roadmap.md`: 2-4 milestones.
   - `design/architecture.md`: first draft (components, data model, key flows, folder layout).
   - `design/design-system.md`: only if there is UI; propose a direction fitting the audience and fill tokens.
   - `security/threat-model.md`: assets, entry points, top 5 risks.
   - `memory/glossary.md` and `memory/preferences.md`: anything stated in the brief.
   - `PROJECT.md` Section 3 commands once known (install, dev, test, lint, build).
6. **Finish**: set `Status: ACTIVE` and `Last updated`; fill Section 4 (phase) and Section 5 (first 3 actions); add the first entry to `tracking/progress-log.md`; update `memory/MEMORY.md`.
7. **Report in at most 10 lines:** what the project is (one line), the stack, MVP scope, first 3 tasks, assumptions to confirm. Ask the user to confirm or correct, then start building.

## Rules
- Keep Section 0 untouched. Add nothing there.
- If the brief is too thin to plan (no idea what's being built), ask for one paragraph instead of generating filler.
