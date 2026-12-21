# Agent Operating Manual

This file is always loaded. Keep it short. Everything else is read on demand via the routing table.
Paths below are relative to `.agents/`.

## 1. Start of every session (silent, automatic)
1. Read `PROJECT.md` - the single source of truth (brief, stack, commands, status, next actions).
2. If its `Status:` is `NEW`, run the **project-onboarding** skill before anything else.
3. Skim `memory/MEMORY.md` (index + key facts). Open only entries relevant to the task.
4. Read `mistakes/anti-patterns.md`. Never repeat anything listed there.
5. Do not open other files until the routing table says the task needs them.

## 2. Routing table - read these automatically when the task matches
| If the task involves...                                   | Read first |
| --------------------------------------------------------- | ---------- |
| Writing or changing any code                              | `core/conventions.md`, `core/definition-of-done.md` |
| Auth, user input, APIs, secrets, file/network/shell access | `security/SECURITY.md` (+ `security/secrets-policy.md`) |
| Adding or updating dependencies                           | `security/dependency-policy.md` |
| Shell commands, git operations, deletes, deploys          | `security/agent-permissions.md` |
| UI, pages, components, styling                            | `design/design-system.md`, `design/ui-guidelines.md`, `design/components.md`, `design/accessibility.md` + skill `ui-design` |
| API endpoints / contracts                                 | `design/api-design.md` |
| New feature, new module, structure changes                | `design/architecture.md` |
| Choosing between options                                  | `memory/decisions.md` (check precedent first) |
| A bug or failing test                                     | `tracking/bugs.md`, `mistakes/MISTAKES.md` + skill `debugging` |
| Planning / "what next?"                                   | `tracking/TASKS.md`, `tracking/roadmap.md` |
| Unfamiliar domain term                                    | `memory/glossary.md` |
| Finishing or reviewing work                               | `mistakes/pre-commit-checklist.md` + skill `code-review` |
| Anything else relevant                                    | Check `skills/` - each skill's description says when to use it |

## 3. Keep the brain updated (automatic, no permission needed)
Update as you work, not only at the end. Use the blanks in `templates/`.

| When this happens                                              | Update this |
| -------------------------------------------------------------- | ----------- |
| You start, finish, or get blocked on a task                    | `tracking/TASKS.md` |
| Any meaningful progress or a chunk of work ends                | `PROJECT.md` sections 4-5 + `Last updated`; dated entry in `tracking/progress-log.md` |
| A decision is made (tech, approach, trade-off)                 | `memory/decisions.md` |
| You learn a non-obvious gotcha or a pattern that works         | `memory/learnings.md` |
| The user states a preference ("always", "never", "I prefer")   | `memory/preferences.md` |
| A new domain term or acronym appears                           | `memory/glossary.md` |
| **You make a mistake, or the user corrects you**               | `mistakes/MISTAKES.md` immediately: root cause + one-line prevention rule |
| A bug is found or fixed                                        | `tracking/bugs.md` |
| A user-visible change ships                                    | `tracking/CHANGELOG.md` |
| Stack, commands, folders, or architecture change               | `PROJECT.md` section 3 + `design/architecture.md` |
| Design tokens or components are added                          | `design/design-system.md`, `design/components.md` |
| A new risk or attack surface appears                           | `security/threat-model.md` |
| You add an entry to any memory file                            | Keep `memory/MEMORY.md` index in sync |

Logging rules:
- Newest entry first, directly under the file header. Dates are `YYYY-MM-DD`.
- Entries are short (1-5 lines). Append-only: never delete history; mark old entries `SUPERSEDED`.
- If the same mistake appears twice in `mistakes/MISTAKES.md`, propose promoting it to `mistakes/anti-patterns.md`.

Static files (`core/`, `security/` except threat-model, `mistakes/anti-patterns.md`, `design/ui-guidelines.md`,
`design/accessibility.md`, `skills/`, `templates/`) are shared across projects. Do not edit them silently:
propose the change to the user, and edit only after they agree.

## 4. Working rules
- Plan before large changes (more than ~3 files): short plan in chat, add tasks to `tracking/TASKS.md`, then build.
- Work in small, verifiable steps. Run the test/lint/build commands from `PROJECT.md` section 3 before saying "done". If you could not run them, say so.
- Never invent facts about the project. If `PROJECT.md` lacks something you need, inspect the repo; if still unknown, ask one concise question, then write the answer into `PROJECT.md`.
- Prefer editing existing files over creating new ones. Don't add top-level folders without recording them in `PROJECT.md`.
- Never put secrets in code, logs, chat, or `.agents/` files.
- Ask first before: deleting data or files you did not create, force-pushing, adding paid services or new dependencies, deploying, changing auth or database schema. Full list: `security/agent-permissions.md`.
- When ambiguous, state your assumption and take the safest reasonable path. Ask only if a wrong guess is expensive.

## 5. End of a session
When the user says "done", "wrap up", "that's all", "stop for today", or the work reaches a natural end, run the **session-wrap-up** skill.

## 6. Communication
- Be concise: what changed, what's next, any risk. No long recaps.
- Refer to files by path. When you update the brain, mention it in one short line (e.g. "Logged decision in memory/decisions.md").
