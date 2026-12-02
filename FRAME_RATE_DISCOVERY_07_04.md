# 07.04 — Frame rate discovery (offline LAB)
Date: 2026-12-02.

## Verified 07.03 prerequisite
At cf60286adae39d2d1b2eeacf3828e19f8ecaa6ea, PR #60: session 46810082717 passed 222 tests including all ten resolution tests; consolidated 46810082736 host and probe passed; source audit 46810082760 passed 107 tests. Distinct aggregate 726 checks (107 audit + 222 session + 63 viewport + 60 negotiation + 38 coexistence + 65 five-app + 29 integration + 56 probe host + 26 APK + 60 Java assertions). Repeat-build and APK independence gates passed. No physical acceptance.

## Scope
Original recovered Phase 07 task 07.04: frame rate analysis. Reuses exact Request and codec query assessment from 07.02; explicit receiver modes are separate synthetic complete lists, not actual receiver reports. Integer requested FPS is bounded by Request; fractional synthetic counter rates use exact rational arithmetic. Encoder-output and receiver-render counter scopes are distinct; samples are tied to generation, exact format, stream and bounded monotonic interval. Stale/future/mismatched samples ignored. Duplicate samples collapse; multiple different samples in one stage conflict (no aggregation, no stream or interval blending). Zero count is a measured LAB zero, not unavailable. No extrapolation across resolution/codec/bitrate/profile/level or FPS. No actual display refresh, sustained rate, hardware measurement, endpoint binding, selection or activation. Samples are synthetic inputs, not live observations; historical snapshots have no expiry policy within a generation. No fractional requested modes or variable-rate performance claims. 07.05 throughput and 07.07 common capabilities remain separate tasks.

## Acceptance
Ten new test methods: expected 232 session methods and 736 distinct checks, pending CI. Actual Android collector, encoded and rendered counters, sustained thermal/load and physical receiver checks remain required. Formal progress 8/160 unchanged. D02-01–D02-07 NOT RUN; no merge or ROAD acceptance.
