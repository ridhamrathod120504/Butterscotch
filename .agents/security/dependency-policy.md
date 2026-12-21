# Dependency Policy  [static]

Every dependency is code you did not write but are responsible for.

## Before adding one (ask the user first - see `agent-permissions.md`)
1. Can the standard library or existing dependencies do it in a few lines? Then don't add it.
2. Check: actively maintained (recent releases), healthy adoption, license compatible, reasonable size, few transitive deps, no history of malicious releases or typosquat risk (verify the exact package name and publisher).
3. Record it in `memory/decisions.md` (name, purpose, alternatives considered).

## When adding or updating
- Pin versions and commit the lockfile. Never hand-edit lockfiles.
- Prefer a release that has been public for at least a couple of weeks over one published in the last few days.
- Review install/postinstall scripts and what the package accesses (network, filesystem, env).
- Run the ecosystem audit (`npm audit`, `pip-audit`, `cargo audit`, `go list -m -u all` / `govulncheck`, etc.) and note results.
- Update in small batches with tests passing between batches. Read changelogs for breaking changes.

## Ongoing
- Audit dependencies at least before each release. Remove unused ones.
- Treat a high/critical advisory in a reachable code path as a blocker for release.
