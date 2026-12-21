# Definition of Done  [static]

A task is done only when every applicable box is true. Say which ones you could not do.

- [ ] Behavior matches the task / acceptance criteria in `tracking/TASKS.md` and `PROJECT.md`
- [ ] Code builds; lint and type checks pass (commands in `PROJECT.md` section 3)
- [ ] Tests added or updated; the full relevant test suite passes
- [ ] Edge cases handled: empty, null, large, invalid, concurrent, offline/error paths
- [ ] Security checked for the touched area (`security/SECURITY.md`); no secrets committed
- [ ] UI work: all states (loading, empty, error, success), responsive, accessible (`design/`)
- [ ] No debug leftovers, dead code, or unrelated changes in the diff
- [ ] `mistakes/pre-commit-checklist.md` passed
- [ ] Docs updated where behavior, setup, or API changed
- [ ] Brain updated: `TASKS.md`, `PROJECT.md` status, and any decision/learning/mistake/bug/changelog entries
