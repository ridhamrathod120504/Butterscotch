---
name: debugging
description: Systematic debugging of errors, crashes, failing tests, wrong output, or "it worked before". Use when the user shares an error message, stack trace, failing test, unexpected behavior, or says something is broken, not working, or regressed. Follows reproduce, isolate, hypothesize, fix, prevent.
---

# Debugging

Don't guess-and-patch. Find the cause, then fix the cause.

## Steps
1. **Check history first.** Search `tracking/bugs.md`, `mistakes/MISTAKES.md`, and `memory/learnings.md` for the same symptom.
2. **Reproduce.** Get a reliable repro (command, input, environment). If you can't reproduce, gather logs/versions/config and say so. Write down expected vs actual.
3. **Read the error fully.** Message, stack trace top and bottom, the first error (not the cascade after it).
4. **Isolate.** Narrow by bisecting: recent changes (`git log`, `git bisect`), inputs, components, environments. Remove variables until the smallest failing case remains.
5. **Hypothesize, then test.** List 2-3 candidate causes ranked by likelihood. Confirm or kill each with a quick experiment (log, assertion, debugger, minimal script). Change one thing at a time.
6. **Write a failing test** that captures the bug, when practical.
7. **Fix the root cause**, minimal and focused. Don't refactor in the same change.
8. **Verify.** The new test passes, the full suite passes, the original repro is fixed, and nearby behavior still works.
9. **Prevent and record.** Log in `tracking/bugs.md`; add a gotcha to `memory/learnings.md`; if the cause was your own mistake, log it in `mistakes/MISTAKES.md` with a prevention rule.

## Rules
- Don't weaken or skip tests to get green. Don't silence the error (`try/catch` and ignore).
- Remove temporary debug code before finishing.
- If stuck after two failed hypotheses, step back, re-read the code path end to end, and tell the user what you've ruled out.
