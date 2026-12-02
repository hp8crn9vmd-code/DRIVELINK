# 09.06 — Screen profile version management (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #80 revision f0e71f2e5b0e5e49b4f0e0fb3a1375c86a6a9ffb: session 46871966643 passed 413 tests including ten change-detection tests; source audit 46871966621 passed 107; consolidated 46871966532 host and probe passed including APK independence and repeat-build. 917 distinct checks.

## Contract
VersionedProfileStore migrates known v1 databases (base, optional hint and lineage tables) to DB v2 in a single BEGIN IMMEDIATE transaction. Refactored initialization hooks so optional tables and version changes commit together. Reject unknown database versions, unexpected object/column layouts, wrong key, malformed or unauthenticated records, orphan hints/lineage. Check all bounded profile, hint and lineage records before and after migration. DB v2 adds explicit record_schema=1 and a version-specific authenticated metadata tag; existing canonical payload/key formats remain v1. Preserve exact profile IDs, revisions, historical snapshots, stale/valid hint status and existing lineage, no fabricated lineage for legacy records. New v2 rows use payload v1 default. Existing handles using the refactored legacy implementation reject a database version change inside transactions; old code predating this change is not guaranteed to detect a live migration. No downgrade. Legacy v1 store classes still support v1 for tests; production would need exclusive versioned entrypoint. No encryption, anti-rollback, process-crash injection, malicious schema defense beyond layout checks, Android integration or physical evidence. Layout check verifies object/column names, not a full security audit of untrusted SQLite schema; caller supplies trusted local path and secret. Recovery from a damaged database belongs to 09.07.

## Acceptance
Ten new test methods expected, 423 session tests / 927 distinct checks pending CI. Phase 09 verified 5/8 (62.5%), implemented 6/8 (75%). Formal 8/160 unchanged, stacked drafts unmerged, D02-01–D02-07 NOT RUN. Next 09.07 corruption recovery after verification.
