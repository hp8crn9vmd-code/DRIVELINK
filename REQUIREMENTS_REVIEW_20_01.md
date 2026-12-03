# 20.01 — Requirements consistency and evidence review / batch 1

Parent `6d9df9ae80b5c71b999a8d59e903154d5381fabd` passed Source audit 47088139537, Dependency Security Verification 47088139536 and Android 47088139681 (targeted rerun after original Maven Central HTTP 429; no security or dependency changes). Earlier runtime and documentation heads remain distinct.

Read-only inventory of this parent: 160 unique task IDs in both CSVs and 160 Markdown rows; zero cross-CSV discrepancies in shared fields; one missing row-local PR link (19.08). 151 distinct linked PRs verified against paged GitHub PR inventory: 8 merged, 143 open draft, all corresponding titles contain task ID. 139 recovered excerpts, 21 PR-label-only titles. 71 VERIFIED_LAB_FIXTURE_ONLY, 62 PROVISIONAL_LAB, 8 APPROVED_PHASE_01, 8 LAB_ONLY_FIELD_GATE_OPEN, 1 LAB_SHARED_ONLY_EXPANSION_BLOCKED, 1 FIELD_READINESS_ONLY_NOT_RUN, 9 RECOVERED_NOT_STARTED. 151/160 is linkage coverage only, not proof of implemented requirements or release readiness.

This batch corrects the row-local 19.08 link and adds an offline standard-library validator plus 14 regression methods. It checks schema, ordered unique task IDs, cross-file text/status/provenance, existing recovery source, PR URL syntax and uniqueness, row-local link, and phase-01-only approval policy. Existing Source audit unit discovery runs the tests; explicit CLI gate added. No network access, dependencies or Android runtime changes. It does not independently establish PR existence, test results, code ancestry, original verbatim plan, field results or formal approval. CI pending. Approval policy is deliberately conservative; any future formal expansion requires explicit reviewed evidence and corresponding policy update.

Next: exact-head CI; per-task evidence and ancestry reconciliation, exceptions and release blockers. No credit for 20.01 until its scope is verified. Field D02-01–07 deferred, 19.01 remains not run, formal 8/160, field 0/7. No release or main merge.

## Batch 2 — immutable observation of PR heads, CI and ancestry

Batch 1 exact candidate `a505824995ca44b2494531f45f0e336da61399e8`: Source audit [47089253619](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47089253619) passed (145 tests, 14 new); consolidated feasibility [47089253792](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47089253792) passed.

New files: `docs/plan/REQUIREMENTS_PR_INVENTORY_20_01.csv` records all 160 plan rows, with 151 plan-linked PRs and two explicitly uncounted observed PRs (#166 field preparation and #174 in progress). API metadata observations are not verified implementation. `docs/plan/REQUIREMENTS_CI_EVIDENCE_20_01.csv` records 16 independently compared phase 18/19 head SHAs, exact workflow run IDs and exceptions. Comparison target is the immutable batch 1 head above. All 16 comparisons reported ahead, behind_by=0 and merge base equal to observed PR head. This establishes ancestry, not preservation of every line or functional correctness.

At these 16 heads, 48 workflow runs succeeded and 2 failed (all observed pull_request runs completed). 14/16 heads had all returned workflows successful, including 19.01 documentation only. The failures are explicitly retained:

- 18.05: security run 47053410736, job 144070732641, failed at committed metadata verification; logs show Maven Central HTTP 429 for Kotlin plugin/reflect. Prior code head d87bb04cad6c6efd7460ad6508885bfab2e50436 passed all three recorded gates; compare to current PR head showed seven documentation-only changed paths and behind_by=0.
- 18.07: security run 47058412145, job 144087521311, failed at the same step; logs show HTTP 429 for Kotlin stdlib/annotations. Prior code head fc1b482ec93dd19548aea71d9cbfd4b4bc1aa0d6 passed all three gates; compare to current PR head showed seven documentation-only changed paths and behind_by=0.

Do not reinterpret these failures as passes at their own SHAs. Later successful integrated gates remain separate evidence; no redundant rerun of superseded historical heads or modification to dependencies, pins, runtime, or security policies. 19.01 source audit alone is not a vehicle test. CI conclusions and ancestry were verified directly in GitHub; per-test XML/artifact contents and per-task implementation review not newly inspected for all 16. Other linked tasks still require exact evidence and ancestry review. No new formal or field acceptance, 20.01 stays open, linkage 151/160; no main merge/release.

## Batch 3 — phases 15–17 head evidence and ancestry (2026-12-03)

Batch 2 `a846560f0673efde4b3fb5333d3e070a749eae2d` passed [Source audit 47089987569](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47089987569) and [consolidated feasibility 47089987454](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47089987454).

Added 24 unique task observations (15.01–17.08) to both inventories. Every comparison against the immutable batch 2 head returned ahead, behind_by=0, merge base equal to the observed PR head. This is commit ancestry, not proof of functional integration. Directly queried all 24 pull_request run sets; for 16.05 and 16.08 no pull_request runs were returned, so queried push runs. Also queried 16.07 push to distinguish the same-head success and failure across events. All recorded runs completed. Batch 3 exact-head observations: 64 successful and 3 failed; additionally 10 successful prior-runtime runs. Run IDs refer to GitHub Actions, not counts of individual tests. This is a scoped observed run set, not exhaustive all-event CI history.

Exceptions retained:
- 16.05: five successful push runs; pull_request set empty.
- 16.07: PR security run 46931448138, job 143640952543, rejected Kotlin Android 2.1.10 marker POM from Gradle Central Plugin Repository during strict verification. Same SHA had four successful push gates, including security 46930106131. Do not overwrite failed result with successful result. Actual mismatch cause beyond rejected artifact not proven by this review.
- 16.08: two successful push Source audit runs at observed head, no PR runs returned. Prior runtime 37b34e2481d337d3d9864fa45c780e22c5482117 passed four push workflows. Comparison to observed head: ahead, behind_by=0, nine documentation-only paths (including README); no new runtime/build delta in that comparison.
- 17.02: PR security 46937887076, job 143664204245, rejected Kotlin Android 2.1.10 marker POM from Gradle Central Plugin Repository. Prior runtime 45df7e1c1598b07ee38fc0d5d32d5bbc4ff07edc passed three push workflows; comparison to observed head: ahead, behind_by=0, eight documentation-only paths (including README).
- 17.08: PR security 46950453772, job 143709875710, failed resolving Kotlin Android 2.1.10 plugin (not found/resolved from listed repositories). Prior runtime a61fa4f834909c504d541f476c233c63089deda1 passed three PR workflows; comparison to observed head: ahead, behind_by=0, eight documentation-only paths (including README). Do not classify the three failures as HTTP 429 without direct supporting evidence.

Cumulative inventory: 40/160 task observations with CI metadata and ancestry review (including 19.01 preparation-only); 113 observed PR entries still metadata-only pending per-task evidence review, 7 without PRs. Cumulative recorded exact-head runs: 112 successes, 5 failures; 16 additional successful prior-runtime runs. Not all artifacts, individual tests, implementation paths or all event histories were inspected. No CI status or task approval changed; no dependency or runtime change; no main merge or release. Continue with phases 12–14. Field tests remain deferred.

## Batch 4 — phases 12–14 head evidence and ancestry (2026-12-03)

Batch 3 `8e3377587ca3f5008eaf7549bf8dbd3604e188e6` passed [Source audit 47090822407](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47090822407) and [consolidated feasibility 47090822661](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47090822661).

Added 24 unique task observations (12.01–14.08) to both inventories. Each observed PR head was compared directly against the immutable batch 3 head; all 24 comparisons returned ahead, behind_by=0, and merge base identical to observed head. All 24 pull_request run queries returned exactly two completed successful workflows (Source audit and Phase 02 consolidated feasibility), 48 successful run IDs, zero failed in this observed set. No duplicate run ID among newly added and previously recorded evidence. No new historical exceptions in this scope. Existing five recorded failures remain unchanged.

Cumulative: 64/160 task observations with CI metadata and ancestry review (including 19.01 preparation-only), 160 successful and 5 failed observed exact-head runs, 16 additional prior-runtime successes. 89 observed PR entries remain metadata-only; seven tasks have no observed PR. This does not prove per-requirement functionality, preservation of all code, all-event historical CI coverage, or physical compatibility. Only workflow metadata and commit ancestry were checked in this batch, not individual test logs or artifacts. No new approval, runtime modification, main merge or release. Next: phases 09–11. Field tests remain deferred.

## Batch 5 — phases 09–11 head evidence and ancestry (2026-12-03)

Batch 4 `4097c87bda0e00d3dbc718f795dbd8bed75fa53d` passed [Source audit 47091282683](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47091282683) and [consolidated feasibility 47091282655](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47091282655).

Added 24 unique observations (09.01–11.08). All 24 direct comparisons against the immutable batch 4 head returned ahead, behind_by=0 and merge base identical to the observed head. All 57 returned pull_request runs completed successfully: phase 09 24, phase 10 17, phase 11 16. No newly recorded failed or duplicate run IDs. These are scoped workflow metadata observations, not individual test log re-execution or artifact inspection.

Acceptance exceptions preserved: 10.06 remains LAB_SHARED_ONLY_EXPANSION_BLOCKED (CARLIFE_EXPANSION_EVIDENCE_10_06.md reviewed; no authenticated OEM expansion grant or real adapter; successful LAB mitigation is not expansion acceptance). 10.08 remains FIELD_READINESS_ONLY_NOT_RUN (HONDA_DISPLAY_FIELD_READINESS_10_08.md reviewed; one source audit success does not establish actual Honda display verification). 09 retains PROVISIONAL_LAB statuses; 11 retains VERIFIED_LAB_FIXTURE_ONLY statuses. No scope promotion, no original task credit for field preparation.

Cumulative 88/160 task observations with CI metadata and ancestry review, including field-preparation records 10.08 and 19.01. 217 successful and 5 failed observed exact-head runs; 16 additional prior-runtime successes. 65 observed PR entries remain metadata-only, seven tasks have no observed PR. This is not implementation acceptance, proof of all code preservation, exhaustive CI history or hardware compatibility. No runtime or security change, new approval, main merge or release. Next phases 06–08. Field tests remain deferred.

## Batch 6 — phases 06–08 head evidence and ancestry (2026-12-03)

Batch 5 `b840dd1381c10a0354b150940877b621c0320dc9` passed [Source audit 47091744408](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47091744408) and [consolidated feasibility 47091744424](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47091744424).

Added 24 unique observations (06.01–08.08). All 24 direct comparisons against the immutable batch 5 head returned ahead, behind_by=0 and merge base identical to observed head. All 71 returned pull_request runs completed successfully: phase 06 23, phase 07 24, phase 08 24. No newly recorded failed or duplicate run IDs. These are scoped workflow metadata observations, not individual test log re-execution or artifact inspection.

Reviewed DISCOVERY_EVIDENCE_06_07.md, CONFIGURATION_VALIDATION_08_07.md and docs/plan/COMPATIBILITY_EVIDENCE_MATRIX.md. 06.07 separates DECLARED, INFERRED, MEASURED and UNKNOWN; measured counters are synthetic fixtures only and physical screen identity, dimensions, permitted viewport and actual FPS remain unknown. 08.07 validates candidate plans against current synthetic trial evidence with fail-closed fallback, not actual configuration application, live adaptation or hardware authority. All 24 task scopes remain PROVISIONAL_LAB; no physical support claim or scope promotion.

Cumulative 112/160 task observations with CI metadata and ancestry review, including two field-preparation records. 288 successful and 5 failed observed exact-head runs; 16 additional prior-runtime successes. 41 observed PR entries remain metadata-only, seven tasks have no observed PR. This does not establish per-task functionality, preservation of every line, exhaustive CI history or real hardware compatibility. No runtime or security change, new approval, main merge or release. Next phases 03–05. Field tests remain deferred.
