# 08.05 — FPS and bitrate selection (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #70 revision 07958222b6d9e2c228fe396228670a6ded1ec522: session 46860366286 passed 315 tests including ten display scaling tests; source audit 46860366507 passed 107 tests; consolidated 46860366336 host and probe passed, including APK independence and repeat-build. Distinct 819 checks.

## Contract
Recompute upstream display and resource gates. Require explicit generation/stream-scoped rate policy: minimum FPS/bitrate, target ceilings, and caller-supplied video-only bitrate budget. Missing/conflicting policy blocks preference. Choose only exact previously eligible FPS/bitrate pairs; highest FPS first then highest bitrate within all limits. Retain every eligible exact encoder/profile/level variant at the chosen pair for 08.06. No interpolation, fabricated mode, cross-codec quality equivalence, measured quality or latency claim, or override of earlier gates. Budget is a synthetic policy input, not a measured link-capacity estimate; no automatic capacity/headroom inference from transfer counters. Audio/control/transport reserves must be accounted for by the budget provider. This is a provisional lexicographic policy, not an experimentally optimal resource/quality tradeoff. No live adaptation, application, or hardware authorization. Alternate geometry fallback and real validation remain outstanding.

## Acceptance
Ten new test methods; expected 325 session tests and 829 distinct checks pending CI. Phase 08 verified 4/8 (50%); implemented 5/8 (62.5%). Formal 8/160 unchanged; stacked drafts unmerged; D02-01–D02-07 NOT RUN. Next 08.06 codec selection after verification.
