# 08.08 — Smart auto configuration integration testing (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #73 revision b7727d5e54bf211e3c7ec29fbacb72fc3f7dcd5a: session 46866812521 passed 345 methods including ten validation/fallback tests; source audit 46866812835 passed 107 methods; consolidated 46866812421 host and probe passed, including APK independence and repeat-build. Distinct 849 checks.

## Integrated acceptance matrix
Ten new deterministic methods exercise the complete raw-evidence-to-proposed-plan pipeline. 72 geometry/budget/FPS/codec-order combinations (six synthetic geometries, two budgets, three FPS ceilings, two codec orders); exhaustive 24-plan failure walk and terminal exhaustion; nine missing-evidence cases and nine conflicting-evidence cases; five resource or receiver changes revoking previous synthetic PASS; 200 generation replacements with stale/foreign/revision-mismatched trials; 200 seeded input permutations; eight freshness-boundary cases; six exact-plan identity mismatch fixtures; contradictory outcomes and alternate-plan synthetic validation. Every applicable scenario checks no activation and no applied configuration. Counts are synthetic cases/iterations, not device tests. No runtime source changes.

## Remaining gates and review findings
The fallback mechanism is an offline stateless decision model, not an executed trial or actual rollback. Caller owns revision advances and the clock; generation/stream/revision/age scoping is not authenticated live evidence. The bounded trial input accepts at most 64 records, and expired failures may become trial candidates again; this does not establish a persistent failure ledger, retry budget or production convergence when the plan space exceeds that bound. Review these limitations before closing the phase; no claim of perpetual no-repeat fallback. Actual capacity, sustainable FPS, latency, quality, thermal behavior, phone/OEM viewport permission, Android density application, touch/audio coexistence, and device rollback remain unverified. No physical tests run. D02-01–D02-07 remain NOT RUN. Stacked drafts unmerged; formal 8/160 unchanged.

## Acceptance
Expected 355 session methods and 859 distinct checks pending CI. Phase 08 verified 7/8 (87.5%); implementation 8/8. Final LAB closure requires passing CI and review of integration findings; recover exact next-phase plan only after that closure.
