# 08.06 — Video codec selection (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #71 revision 05dd1c6300144a9a5b07f397bf194ebacd1b95e6: session 46860785968 passed 325 tests including ten rate-selection tests; audit 46860786090 passed 107; consolidated 46860785996 host and probe passed, including repeat-build and APK independence. 829 distinct checks.

## Contract
Recompute upstream rate selection and require explicit generation/stream-scoped codec policy. Ordered MIME and implementation allowlists; rank reported implementation first, MIME second, then canonical name and exact profile/level identifiers for deterministic ties. No built-in preference for AVC/HEVC, hardware/software, or unknown; these are explicit policy decisions and not measured efficiency. Unknown implementation is permitted only if explicitly listed; conflict never allowed. No name heuristics. Retain exact requested format and encoder identity. Missing/conflicting policies defer; no eligible codec produces no preference. No fallback to another geometry or rate pair, no fabricated mode, no codec initialization, no measured stability/latency/energy claim, no runtime activation. A jointly feasible search across earlier preferences is not implemented; validation and safe fallback belong to later work. Profile/level tie ordering is deterministic only, not quality ranking.

## Acceptance
Ten test methods expected; 335 session tests and 839 distinct checks pending CI. Phase 08 verified 5/8 (62.5%), implemented 6/8 (75%). Formal 8/160 unchanged; stacked drafts unmerged; D02-01–D02-07 NOT RUN. Next 08.07 verification and safe fallback after CI.
