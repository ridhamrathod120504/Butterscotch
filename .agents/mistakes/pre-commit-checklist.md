# Pre-commit Checklist  [static]

Run through this before declaring work finished or committing. Takes one minute.

1. `git status` / `git diff` - is every changed file intended? Any unrelated edits?
2. Debug leftovers: `console.log`, `print`, `debugger`, `TODO` without a task, commented-out code?
3. Secrets: any key, token, password, or `.env` content in the diff?
4. Tests: new/updated and passing? Did I actually run them?
5. Lint / types / build: clean?
6. Edge cases: empty, null, error, large input, slow network?
7. UI: loading, empty, error states; mobile width; keyboard and labels?
8. Anti-patterns: skim `anti-patterns.md` - did I violate any?
9. Recent mistakes: skim the top 5 of `MISTAKES.md` - am I repeating one?
10. Brain: `TASKS.md`, `PROJECT.md` status, and relevant logs updated?
