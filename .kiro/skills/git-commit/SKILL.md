---
name: git-commit
description: Create clean git commits, branches, and PR descriptions following Conventional Commits. Use when the user says commit, make a commit message, push, branch, open a PR, or squash, or when finishing a task that should be committed.
---

# Git Commit

## Before committing
1. `git status` and `git diff` (staged and unstaged). Every change must be intended. Unrelated edits: leave them out or ask.
2. Run `mistakes/pre-commit-checklist.md`: no secrets, no debug leftovers, tests and lint pass.
3. Stage deliberately (`git add -p` or named files), not blindly `git add .`.

## Commit message
```
type(scope): imperative summary under ~72 chars

Optional body: why this change, what it affects, trade-offs.
Refs: TASK-NNN
```
Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `style`, `build`, `ci`, `chore`, `revert`. Mark breaking changes with `!` and a `BREAKING CHANGE:` footer.

## Practices
- One logical change per commit; split mixed work.
- Branch names: `feat/...`, `fix/...`, `chore/...`, `docs/...`.
- Pull requests: use `templates/pull-request.md`.
- Update `tracking/CHANGELOG.md` for user-visible changes and `tracking/TASKS.md` for the finished task.

## Needs approval first (see `security/agent-permissions.md`)
`git push`, force operations, rebase/amend of published commits, merging, tagging, `--no-verify`. Never rewrite shared history.
