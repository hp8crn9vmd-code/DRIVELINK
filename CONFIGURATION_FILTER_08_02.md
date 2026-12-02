# 08.02 — Unsupported configuration filtering (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #67 revision 18d070bbb32ca085fafcb1f0cf3918f6a7de26a0: session 46858910714 passed 285 methods including 10 candidate methods, audit 46858910752 passed 107, consolidated 46858910786 host and probe passed. 789 distinct checks, repeat-build and APK independence passed.

## Contract
Recompute raw exact candidate evidence from 08.01. No rejected, unknown or conflicting common mode is reintroduced. Explicit caller-supplied bounded LAB policy limits for width, height, FPS, video bitrate and requested pixel rate, scoped to generation and stream. Equal boundary allowed, excess rejects with all reasons. Missing or contradictory limits defer; duplicate limits collapse. Current resource snapshot must declare low-memory and thermal status. Missing/conflicting resource evidence, low-memory pressure or thermal status >=3 defer (conservative LAB policy, not physical device limits or user-approved runtime threshold). Explicit limit violation takes precedence over deferral; preserve all reasons. No hardcoded device memory size, CPU minimum, USB nominal speed or inference of sustainable capacity from observed counters. No resource-sample expiry within generation beyond upstream future/stale-generation rejection. Policy limits are not authenticated, calibrated or measured; eligible means passes supplied LAB constraints only. No ranking, selected configuration, activation, actual bandwidth budget or simultaneous modality verification. Production policy and device measurement remain required.

## Acceptance
Ten test methods expected; 295 session methods and 799 distinct checks pending CI. Phase 08 verified 1/8 (12.5%), second task implemented pending verification. Formal 8/160 unchanged, stacked drafts unmerged, D02-01–D02-07 NOT RUN. Next 08.03 resolution selection, after verification.
