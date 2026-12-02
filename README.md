# DRIVELINK

Independent Android phone-to-car USB projection project. Target V1.0; governing Engineering Master Plan V3.0 (exact archival copy pending). Tablet excluded.

Phase 01 static audit accepted: 8/160 tasks (5%), 1/20 phases. Phase 02 physical feasibility remains unproven; Phase 03–10 preparation is provisional LAB only. Tested LAB checkpoint PR #91 (2001829d58b632938ba372a4963534bbc86147ce): 1,025 distinct checks, no device projection claim. Phase 10 LAB 6/8; 10.06 expansion blocked and 10.08 physical test NOT RUN. Diagnostic USB probe only; no real vehicle compatibility, no ROAD or merge approval.

See [project status](PROJECT_STATUS.md), [current engineering audit](ENGINEERING_STATUS_2026_12_02.md), [progress history](PROGRESS.md), [consolidated diagnosis](PHASE_01_DIAGNOSTIC_REPORT.md), [decisions](DECISIONS.md), [CI review](CI_AUDIT_REPORT.md), [USB quality report](PHASE_04_USB_REPORT.md), [source pins](references/sources.json), [field protocol](FIELD_TEST_PROTOCOL.md) and [reconciliation review](docs/reconciliation/MAIN_LAB_REVIEW_2026_12_02.md). Strict dependency verification checkpoint documented in CI audit; it is not publisher authenticity or production acceptance. No third-party code import approved.

Project Control V1.4.9 is separate project-management tooling, not Android task credit; its historical acceptance evidence is [here](project-control/ACCEPTANCE.md). Website numbering may differ from the unrecovered original plan. See [main progress snapshot](docs/reconciliation/MAIN_PROGRESS_SNAPSHOT.md). The CI cost plan below is retained verbatim from main; status details in [CI-01 audit](docs/ci/CI-01-AUDIT.md). No cost-control settings or optimization acceptance inferred.


## Engineering master plan — start here

[MASTER_PLAN.md](MASTER_PLAN.md) — consolidated 20-phase / 160-task operational reference (not a verbatim original archive). [Execution matrix](docs/plan/EXECUTION_MATRIX.csv) · [Traceability](docs/plan/MASTER_PLAN_TRACEABILITY.csv) · [Continuation checkpoint](docs/plan/CONTINUATION.md). Verified LAB checkpoint PR #139: 1650 distinct checks, 700 integration tests; Phase 15 LAB 8/8; 16.01 candidate awaiting CI. Formal 8/160 (5%), physical 0/7 NOT RUN. Owner-directed LAB preparation through Phase 20 precedes real execution; no ROAD acceptance implied.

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
Owner-directed [parallel readiness](docs/plan/PARALLEL_READINESS.md) supplements the original 160 tasks, prioritizing strength reinforcement and weakness remediation in parallel independent LAB workstreams before real implementation. PR #143 passed 1706 distinct checks, 756 integration; Phase 16 LAB 4/8. No actual vehicle acceptance; main unchanged pending approved merge.
