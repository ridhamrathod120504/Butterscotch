# .agents - reusable project brain

Drop this folder (plus the root `AGENTS.md` and `.kiro/`) into any project. The agent reads and maintains it automatically.

## Quick start for a new project
1. Copy into the project root: `.agents/`, `AGENTS.md`, `.kiro/`.
2. Open `.agents/PROJECT.md` and write whatever you know in **Section 0**.
3. Start a chat in Antigravity or Kiro. Say anything (e.g. "let's start"). The agent loads the brain, sees `Status: NEW`, and runs onboarding.
4. From then on, just give tasks. The agent keeps `PROJECT.md`, tasks, decisions, mistakes and logs updated on its own.

## How it loads automatically
| Tool        | What loads automatically | How |
| ----------- | ------------------------ | --- |
| Antigravity | `AGENTS.md` (root) and `.agents/AGENTS.md` are always on. Skills in `.agents/skills/` are discovered by description. | Native |
| Kiro        | Root `AGENTS.md` is always on. `.kiro/steering/project-brain.md` (`inclusion: always`) injects `.agents/AGENTS.md` and `.agents/PROJECT.md` live. Skills are read from `.kiro/skills/`. | Native + bridge |

Antigravity reads skills from `.agents/skills/`; Kiro reads them from `.kiro/skills/`. Keep `.agents/skills/` as the master copy and sync:
- macOS/Linux: `bash .agents/scripts/sync-kiro.sh`
- Windows: `powershell -ExecutionPolicy Bypass -File .agents/scripts/sync-kiro.ps1`

## Folder map
| Folder | Purpose | Type |
| ------ | ------- | ---- |
| `PROJECT.md` | The one file: brief, stack, status, next actions | Per project |
| `AGENTS.md` | Operating manual + routing table | Static |
| `core/` | Conventions, definition of done | Static |
| `memory/` | Index, decisions, learnings, preferences, glossary | Per project (grows) |
| `mistakes/` | Mistake log, anti-patterns, pre-commit checklist | Log per project; anti-patterns shared |
| `security/` | Rules, secrets, agent permissions, OWASP, deps, threat model | Static (threat-model per project) |
| `tracking/` | Tasks, roadmap, bugs, progress log, changelog | Per project |
| `design/` | Architecture, API, design system, UI rules, components, a11y | Mixed |
| `skills/` | Reusable playbooks (`SKILL.md` per folder) | Static |
| `templates/` | Blank entry formats the agent copies | Static |
| `scripts/` | Skill sync for Kiro | Static |

## Reusing across projects
- Copy as-is: everything marked Static.
- Reset per project: `PROJECT.md`, `memory/*`, `tracking/*`, `design/architecture.md`, `design/design-system.md`, `design/components.md`, `security/threat-model.md`, `mistakes/MISTAKES.md`.
- Carry forward: lessons from `MISTAKES.md` that you promoted into `mistakes/anti-patterns.md`. Copy that file back into your master kit so every future project starts smarter.

## Safety notes
- Never put secrets in any file in this folder. Commit `.agents/` to git so it travels with the repo.
- Keep `.agents/AGENTS.md` short (it loads every turn). Put detail in the other files.
