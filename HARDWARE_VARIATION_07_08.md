# 07.08 — Hardware and capability variation tests (offline LAB)
Date: 2026-12-02.

## Verified 07.07 prerequisite
PR #64 revision de6208242bc6f1004e38d84806518952c911c66e: source audit 46847664030 passed 107 tests; session 46847664100 passed 262 tests including ten common capability tests; consolidated 46847664140 host and probe passed. Distinct aggregate 766 checks (107 audit + 262 session + 63 viewport + 60 negotiation + 38 coexistence + 65 five-app + 29 integration + 56 probe host + 26 APK + 60 Java assertions). Repeat-build and APK independence passed.

## Variation acceptance matrix
Ten independent test methods exercise 144 geometry/codec/rate combinations, 64 declaration truth-table combinations, 32 phone resource/API combinations, nine codec implementation-flag combinations, 64 audio/touch intersections, 12 counter combinations, 500 generation replacements with fresh and stale evidence, 500 seeded exact-format mutations, duplicate/order invariance, and maximum bounded inventory (128 codec records x 64 requests). Counts are synthetic test cases or iterations, not real tested device counts. Independent expected results check exact support, conflict precedence, unknown versus negative, separate diagnostic counters, generation isolation and absence of authorization or automatic selection. No runtime model changes in this task. Phone-resource checks are separate from the common-candidate analysis, not actual resource-based configuration.

## Required physical verification (NOT RUN)
Representative Android phones across supported API levels and resource classes, actual USB roles and cable reconnects, independent receiver protocol evidence on owned stationary vehicles including target portrait Honda e:NS1, actual codec initialization/encoding and receiver render, exact viewport and touch mapping, audio routing, sustained transfer and thermal behavior, OEM coexistence and recovery. Record device/firmware scope, build hash, test setup, measured values, failures and evidence; do not claim universal compatibility. D02-01–D02-07 remain NOT RUN. Actual plan archive incomplete. No merge or production/ROAD acceptance.

## Acceptance status
Expected 272 session methods and 776 distinct aggregate checks, CI pending. Phase 07 LAB checkpoints 7/8 verified before this revision, 8/8 only if all checks pass. Formal 8/160 unchanged. Next step: inspect complete CI evidence and review all Phase 07 checkpoints before any further phase; recover exact next-phase original plan sequence rather than inventing tasks.
