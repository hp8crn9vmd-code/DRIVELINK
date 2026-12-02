# DRIVELINK

Independent Android phone-to-car USB projection project. Target V1.0; governing Engineering Master Plan V3.0 (exact archival copy pending). Tablet excluded.

Phase 01 has formal approval for 8/160 tasks. The review branch has verified Phase 16 in the LAB, including all 30 settings. Physical USB and vehicle validation await D02-01 through D02-07. [Phase 16 report](SETTINGS_EFFECTS_16_08.md).

See [project status](PROJECT_STATUS.md), [current engineering audit](ENGINEERING_STATUS_2026_12_02.md), [progress history](PROGRESS.md), [consolidated diagnosis](PHASE_01_DIAGNOSTIC_REPORT.md), [decisions](DECISIONS.md), [CI review](CI_AUDIT_REPORT.md), [USB quality report](PHASE_04_USB_REPORT.md), [source pins](references/sources.json), [field protocol](FIELD_TEST_PROTOCOL.md) and [reconciliation review](docs/reconciliation/MAIN_LAB_REVIEW_2026_12_02.md). Strict dependency verification checkpoint documented in CI audit; it is not publisher authenticity or production acceptance. No third-party code import approved.

Project Control V1.4.9 is separate project-management tooling, not Android task credit; its historical acceptance evidence is [here](project-control/ACCEPTANCE.md). Website numbering may differ from the unrecovered original plan. See [main progress snapshot](docs/reconciliation/MAIN_PROGRESS_SNAPSHOT.md). The CI cost plan below is retained verbatim from main; status details in [CI-01 audit](docs/ci/CI-01-AUDIT.md). No cost-control settings or optimization acceptance inferred.


## Engineering master plan — start here

The working plan covers 20 phases and 160 tasks. PRs link to 136 task IDs. 17.01 visual identity passed LAB CI on 2323df4; 17.02 phone UI passed LAB CI; next 17.03 first-setup journey. [PR #149](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/149). [Master plan](MASTER_PLAN.md) · [Execution matrix](docs/plan/EXECUTION_MATRIX.csv) · [Traceability](docs/plan/MASTER_PLAN_TRACEABILITY.csv) · [Continuation checkpoint](docs/plan/CONTINUATION.md).

## CI efficiency and cost control — Engineering plan addendum

Status: planned; no optimization is accepted until measured and verified. This addendum extends Engineering Master Plan V3.0 without replacing existing acceptance gates or changing product scope.

### Baseline and billing policy

User-provided December 2026 billing snapshot: 2,000 Linux Actions minutes ($12.00 gross), Actions storage 0.12 GB-hr (<$0.01), Codespaces compute 0.92 h ($0.17), Codespaces storage 0.33 GB-month ($0.02); repository total $12.19 gross, $0 net at the snapshot. These are billing observations, not a workflow-level diagnosis. Repository visibility was verified public on 2026-12-02. Standard GitHub-hosted runners for public repositories are free under applicable GitHub terms; larger runners, storage and Codespaces may incur charges. Do not assume all services are free. Account owner must review [budgets and alerts](https://github.com/settings/billing/budgets), configure zero additional paid spend and stop-usage controls where supported, and verify coverage; never enable paid runners or Codespaces without explicit approval.

### Execution sequence (CI-01 through CI-10)

| ID | Implementation | Acceptance evidence |
|---|---|---|
| CI-01 | Inventory every workflow, trigger, job, runner, matrix, dependency, required check, artifact and retention setting. Collect run IDs, attempts, durations, outcomes and event types; distinguish queue time from execution time. | Versioned inventory and baseline report; identify missing data explicitly. |
| CI-02 | Attribute runner minutes to workflows and events; identify duplicate push/PR runs, repeated builds, retries, matrix overlap and slow steps. Separate billing data from estimated runtime. | Ranked causes with run links and reproducible calculations; no unsupported attribution. |
| CI-03 | Design a trigger matrix: one authoritative validation per candidate revision where feasible; retain protected-branch, release, merge-queue (if enabled), scheduled and manual checks as needed. | Event test matrix proving required checks remain available for every merge path. |
| CI-04 | Add scoped concurrency groups for superseded runs on the same PR/ref and workflow; cancel obsolete non-release runs only. Do not cancel unrelated branches, releases or deployments. | Two successive revisions demonstrate cancellation of the obsolete run and successful latest validation. |
| CI-05 | Optimize Gradle dependency and build caching using supported actions, wrapper/JDK/OS and relevant build-input keys. Avoid overlapping caches and secret-bearing paths; restrict untrusted cache writes. Keep strict dependency verification. | Cold and warm builds pass identical gates; record cache hit rates and timing; verify invalidation after dependency changes. |
| CI-06 | Classify changes by affected components and dependencies. Use an always-running required gate to report applicable checks; unknown paths, build scripts, security configuration and shared code trigger full validation. | Test docs-only, code, dependency, workflow and mixed changes; no required check remains pending or silently skipped. |
| CI-07 | Consolidate redundant build steps and reuse outputs only for identical trusted inputs with integrity checks. Preserve independent checks where needed. Set explicit job timeouts and bounded retries. | Compare test inventory, security results and artifact hashes against baseline; inject failures to prove gates reject them. |
| CI-08 | Minimize artifact/log retention consistent with evidence requirements; avoid uploading unnecessary intermediates. Preserve acceptance evidence and release provenance. Review Codespaces lifecycle and storage separately. | Retention inventory and evidence retrieval test; no paid resources enabled without approval. |
| CI-09 | Validate security and regression behavior: least-privilege tokens, pinned action revisions, no secrets in public logs/caches/artifacts, no unsafe execution of untrusted PR code, strict verification, all mandatory tests and release gates. | Full clean build, test and security results; required-check mapping; negative tests; rollback procedure. |
| CI-10 | Measure comparable before/after runs and monitor weekly; publish results and residual risks. Roll back any optimization that weakens coverage or reliability. | Reviewed report with run links, baseline/after metrics, and explicit acceptance decision. |

### Measurement and governance

- Record total runner minutes (sum of job execution durations), minutes per validated revision, duplicate-run rate, median and p95 validation duration, cache hit rate, failure/retry rate, cancellation count, artifact storage and gross/net billed cost separately.
- Compare equivalent revisions, runner types and test scopes; distinguish cold and warm caches and report sample size. Initial engineering target: at least 30% fewer runner minutes per comparable validated revision, subject to baseline evidence; not a guaranteed result or permission to remove checks.
- Preserve all mandatory unit, integration, protocol, security, dependency-verification and release checks applicable to each revision. Full validation remains required for release and high-risk changes. Physical vehicle compatibility requires separate real-device evidence.
- Execute tasks in order on reviewable branches, one logical change at a time; record commit SHA, run IDs, results, unresolved issues and next task. Obtain approval before merging workflow changes. No task is complete merely because documentation exists.
- Track CI tasks separately from the original product-task denominator until the governing master plan is reconciled; do not inflate product completion percentages.
- Stop and investigate any unexpected charge, missing required check, security regression or unexplained test-count reduction. Account billing controls require owner verification.

References: [Actions billing](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions), [GitHub Actions documentation](https://docs.github.com/en/actions).


## Parallel readiness programme (2026-12-02)
The seven workstreams continue on the review branch. Batch 05 recorded 1751 host and probe checks, including 801 integration tests. [Parallel workstreams](docs/plan/PARALLEL_READINESS.md).


**Batch 07 / 17.02 checkpoint:** native offline LAB phone UI and pure Kotlin presentation tests submitted in [PR #150](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/150), code commit `45df7e1c1598b07ee38fc0d5d32d5bbc4ff07edc`. 17.02 LAB CI verified on `45df7e1c1598b07ee38fc0d5d32d5bbc4ff07edc`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073248), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073266), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073251) all passed. Next: 17.03 offline first-setup journey. Formal 8/160; field 0/7; no main merge. 130/160 linked (81.25%). No real USB operation. Keep ROAD disabled.


**Batch 08 / 17.03 checkpoint:** offline first-setup reducer and native LAB controls submitted in [PR #151](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/151), code commit `bbaf2c0c47b8f357e9e372345ea1ed9cb390c8b5`. Six simulated steps and five failure paths; four JUnit test methods. 17.03 LAB CI verified on `bbaf2c0c47b8f357e9e372345ea1ed9cb390c8b5`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935345576), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935345575), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935345601) all passed. Formal 8/160; field 0/7; no main merge. Next: 17.04. 131/160 linked (81.875%); formal 8/160; field 0/7. No actual USB permission, connection, configuration, persistence or main merge.


**Batch 09 / 17.04 checkpoint:** bounded five-app LAB layout and noninteractive phone preview in [PR #152](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/152), code `77dc7e15da545a86bf7d4334c65bd99555fa8247`. Five synthetic screen fixtures, RTL, 64dp target geometry, fail-closed OEM and grants, parked-only YouTube eligibility. Five JUnit methods; 17.04 LAB CI verified on `77dc7e15da545a86bf7d4334c65bd99555fa8247`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935635324), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935635311), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935635319) all passed. Formal 8/160; field 0/7; no main merge. Next: 17.05 portrait/Honda permitted-area layout. 132/160 linked (82.5%); formal 8/160; field 0/7. No real projection, app launch or main merge.


**Batch 10 / 17.05 checkpoint:** portrait grant ownership, single-entry layout cache and three additional synthetic fixtures in [PR #153](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/153), code `b02ffbc5dc4d17f39d6dbe693b9f494d0dc9f63f`. Four JUnit methods; 17.05 LAB CI verified on `b02ffbc5dc4d17f39d6dbe693b9f494d0dc9f63f`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46936524855), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46936524521), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46936524529) all passed. Formal 8/160; field 0/7; no main merge. Next: 17.06 landscape responsive layout. 133/160 linked (83.125%); formal 8/160; field 0/7. Honda-inspired dimensions are hypothetical, not measured. Actual grant freshness adapter, density, projection and performance require later field evidence. No main merge.


**Batch 11 / 17.06 checkpoint:** adaptive landscape side/bottom rails, aspect-fit geometry and logical preview preference across synthetic orientation changes in [PR #154](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/154), code `061bc88b723025b7e4aac56235d94a9ce1a2b121`. Five additional synthetic ratios, four new JUnit methods and updated geometry regression; 17.06 LAB code CI verified on `061bc88b723025b7e4aac56235d94a9ce1a2b121`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46938084186), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46938084195), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46938084192) all passed. Documentation successor `2eeffad568b14790f602fc50ae8189c556c4347c` changes only seven plan paths; its Android and audit passed, security run 46938216085 still pending at observation. Exact-head CI and formal approval remain separate gates. Formal 8/160; field 0/7; no main merge. Next: 17.07 nonstandard displays. 134/160 linked (83.75%); formal 8/160; field 0/7. No real app-state persistence, video, projection or measured performance. No main merge.


**Batch 12 / 17.07 checkpoint:** adaptive font geometry budget, fail-closed nonstandard viewport and preview hit boundaries in [PR #155](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/155), code `03fcd52bc150a3b6363283151e726aa6304ff4d7`. Four new JUnit methods, 13 synthetic fixtures across five scale values and two directions; 17.07 LAB code CI verified on `6104602ed6c810c9fd703eb4f62c5f478c7b4454`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46940100537), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46940100861), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46940100527) all passed. Prior strict mismatch run 46939505478 resolved for this tested commit by exclusive Maven Central marker resolution; pinned hashes unchanged. Remote availability is not guaranteed. Exact-head CI and formal approval remain separate gates. Formal 8/160; field 0/7; no main merge. Next: 17.08 usability/accessibility/safety. 135/160 linked (84.375%); formal 8/160; field 0/7. Actual font metrics, rendering, receiver density, touch dispatch and resource measurement unverified. No main merge.


**Batch 13 / 17.08 checkpoint:** LAB usability/accessibility/safety contract, explicit bilingual statuses, contrast tests, observed OEM revision replay rejection and ambiguous preview hit rejection in [PR #156](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/156), code `a61fa4f834909c504d541f476c233c63089deda1`. Five new JUnit methods, 312 synthetic policy combinations, device acceptance matrix NOT_RUN; CI pending. 136/160 linked (85%); formal 8/160; field 0/7. Native device accessibility, actual rendering, touch, real vehicle behavior and human usability unverified. No main merge.
