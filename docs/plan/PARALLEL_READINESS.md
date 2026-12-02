# DRIVELINK — Parallel readiness programme (owner decision 2026-12-02)

## Decision and scope
Owner requested simultaneous strengthening and weakness remediation, including when physical tests are unavailable, followed by actual implementation. This operational addendum supersedes strictly serial scheduling in sections 14–15 of MASTER_PLAN.md only. Original 20 phases / 160 tasks, constraints, approval requirements, safety and field acceptance remain unchanged. No new credit in that denominator. Parallel means independent workstreams advance in the same review batches wherever dependency ordering allows; not autonomous/background execution or mandatory concurrent CI. Each batch produces code/tests or concrete review evidence; planning alone does not close a track.

## Tracks
| ID | Track | Linked work | Deliverable and gate | State |
|---|---|---|---|---|
| P01 | تعزيز المحركات والعقود | 16.05–16.08؛ 05–15 regression | Complete remaining settings and revisit cross-engine invariants; retain independent Python oracle; negative/boundary tests; measure coverage gaps, not count alone. Exact-head CI, traceable defects and independent expected outputs; no physical claims. | IN_PROGRESS |
| P02 | جاهزية Kotlin وإزالة فجوة Python | 03–16; 18.07 | Inventory LAB-to-Kotlin mapping, typed contracts, pure JVM parity tests and bounded ownership; no production Android adapter until field gates. Python stays outside runtime. Per engine parity matrix, compiled offline Kotlin tests, explicit unported items; no fake CarLife wire path. | PLANNED |
| P03 | الأمان والخصوصية والتراخيص | 01.02; 18.01–18.08; 20.02 | Review permission/clock/ownership/storage issues, dependency graph and provenance; least privilege, logs, license options without selecting owner license. Verified fixes, negative tests, SBOM/license decision blockers explicitly tracked. | IN_PROGRESS |
| P04 | الواجهة وتجربة الاستخدام | 17.01–17.08; 16.06 | Original design tokens, accessible Arabic/English mock UI and pure state presenter; portrait/landscape/split/square/ultrawide; distinguish unsupported and unknown. Offline design and UI state tests, no claim of actual car rendering. | PLANNED |
| P05 | الأداء والموارد والتوافق | 10.08; 12; 19.01–19.08 | Repeatable host stress and deterministic fixtures; benchmark harness, bounded resources, fault injection and hardware test matrix. Comparable host baseline, reproducible workload, real metrics remain NOT RUN. | PLANNED |
| P06 | البناء والدمج والإصدار | CI-01–10; 20.01–20.08 | Audit stacked PR ancestry, coherent integration candidate on review branch, strict Gradle verification, reproducible debug builds, release checklist. Validated integration head, explicit merge approval, no production signing/release until gates. | PLANNED |
| P07 | جدوى USB وCarLife والتطبيقات | 02.01–02.08; 04–06; 13–15 | Trace authorized protocol facts, public Android APIs and receiver dependencies; prepare evidence capture, stop rules and app support matrix; never send synthetic DLS1 to receiver. Reviewable independent evidence plan; D02-01–07 remain NOT RUN until real phase. | PLANNED |

## Work rules
- Complete prerequisites before dependent changes; combine disjoint changes into reviewable commits where practical. Track changes and defects against original IDs; no duplicate counted tests. Keep a single integration lineage and avoid independent incompatible copies. No change to main or merge/release without owner approval.
- Strengths are acceptance assets: preserve scoped ownership, bounded queues, fail-closed errors, strict dependency checks, evidence provenance, test regressions. Review new cases with an independent expected result; do not inflate test count with repeated runs.
- Weaknesses become actionable: Python-only runtime gap -> pure Kotlin parity and adapter contracts; unsupported protocol -> independent documented evidence/gates; UI gap -> offline design and state testing; performance gap -> reproducible harness; stack/CI gap -> integration rehearsal; license/security gap -> decisions and negative tests.
- Offline Kotlin work is pure JVM/LAB preparation, not production vehicle I/O. No actual CarLife handshake, media capture, app dispatch, privileged input, ROAD operation, APK release or real installation is claimed or authorized here. No root, wireless debugging, Android Auto, added server/hardware, firmware changes or safety bypass.
- Record explicit states PLANNED, IN_PROGRESS, LAB_VERIFIED, FIELD_BLOCKED, OWNER_DECISION. LAB completion requires code/evidence and exact revision validation, not merely documentation. Field-only work produces a testable procedure and an honest blocked result; it cannot be closed as field verified.
- Every review batch reports original plan progress, parallel track evidence and blockers, source SHA, actual tests, next work and owner approval. Minimize CI duplication, do not disable checks or enable paid resources.
- After all offline deliverables and cross-track review, revisit D02-01 through D02-07 in dependency order. Validate actual authorized USB and CarLife feasibility before production integration; if unsupported, stop and record scope decision. Only then port/connect production Android adapters, test on stationary car and devices, and evaluate release gates. Kotlin parity code can be reused after review, not assumed production ready.

## Baseline and first batch
PR #143 exact head 67548a1ebeecb3fd6d441d3046ce0ad1b2c72340, source audit 46926318072 and consolidated 46926317898 passed. 12/12 applied-setting tests, 756 integration, 1706 distinct checks. Original phase 16 LAB 4/8; 124 linked tasks; formal approval 8/160, 0/7 physical gates. Branch main is not changed. Latest verified earlier Android build 46885851475 at 4ffd8f16a648a5d5b34893fbd6fef1f97fe7eeed; no changed android/** or workflow files between that revision and PR #143. Not a new build.
First batch: P01/P03 fix accepted permission revocation with a storage clock ahead of route clock; preserve monotonic store clock and clear historical hint, also on delete failure. Regression tests pending. P02 initial mapping below is inventory, not Kotlin port. P04–P07 planned, not implemented. Next batch: 16.05 + measurement provenance, Kotlin pure parity specification and UI state model; continue independent remediation without waiting for physical tests.

## Initial port inventory (P02)
| Module | Existing implementation | Pure Kotlin preparation | Production gate |
|---|---|---|---|
| USB | android/app/src/lab/.../usb; separate Java probe | Extend generation/cancellation/transport parity | D02-01/02 |
| Protocol | feasibility/session-model | Typed parser/state fixtures; synthetic protocol never transmitted | D02-03 |
| Geometry/config/profiles | feasibility/session-model, viewport-model, display-negotiation | Pure geometry and configuration parity; unknown support | D02-04/05 |
| Display/video/touch | feasibility/integration | Bounded queue and frame/receipt parity | D02-04/05/06 |
| Audio/apps | feasibility/five-apps, integration | Permission/focus/eligibility state parity | D02-06/07 |
| Recovery/settings | feasibility/integration | State, storage, request/ack/measurement parity | D02-01–07, Android storage and API validation |
| UI | project-control/index.html is project management, not product UI | Offline presenter and design system | Android and OEM rendering review |

## Known unresolved decisions
Owner product license and permissible reuse; actual CarLife support; actual screen grant/fullscreen; app public API/capture/voice support; physical performance, crash and leak results; Android durable recovery and actual media rollback; integration and release approvals. No guarantee of universal compatibility.
