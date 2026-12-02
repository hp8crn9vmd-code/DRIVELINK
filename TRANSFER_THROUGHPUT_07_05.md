# 07.05 — Data transfer throughput (offline LAB)
Date: 2026-12-02.

## Verified 07.04 prerequisite
PR #61 revision 0327c9cc03be43fa89b2ce66d1e78ed4833ddfb3: session 46842227664 passed 232 tests including 10 frame-rate tests; source audit 46842227469 passed 107 tests; consolidated 46842227649 host and probe passed. Distinct aggregate 736 checks (107 audit + 232 session + 63 viewport + 60 negotiation + 38 coexistence + 65 five-app + 29 integration + 56 probe host + 26 APK + 60 Java assertions). Repeat-build and APK independence passed.

## Scope
Task 07.05 from PHASE_07_RECOVERED_PLAN.md. Adds exact rational transfer and payload bit rates, payload fraction and independent direction evidence. Samples are bounded deltas from a caller-supplied consistent observation layer, with explicit stream, generation and monotonic interval. Missing payload is not zero. Zero total has undefined payload fraction. Duplicate samples collapse; multiple differing intervals or values within the same stream/direction conflict rather than aggregate. Stale, foreign-stream and future samples excluded. Stream tokens redacted in sample repr. No active probing or USB I/O, nominal speed assumption, physical capacity, sustained throughput, transport headroom or activation inference. No live counter collector. Synthetic sample bounds are not USB hardware limits. Actual measurement requires stationary physical testing and explicit layer/accounting definitions, counter reset/wrap handling and representative repeated windows.

## Acceptance
10 new test methods, expected 242 session methods and 746 distinct checks; pending CI. Engineering milestone 07.01–07.04: 4/8 LAB checkpoints verified (50% of phase 07 task count). Formal 8/160 (5%) unchanged; original plan archive incomplete, stacked PRs not merged, D02-01–D02-07 NOT RUN. Do not interpret counts as hardware or production completion. No new CI optimization work.
