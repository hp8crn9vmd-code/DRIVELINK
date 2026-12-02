# CI-01 — Workflow audit (partial evidence baseline)
Date: 2026-12-02. Status: IN PROGRESS; not accepted. No workflow changes.

## Sources and scope
- User billing snapshot: 2,000 Linux Actions minutes, $12 gross Actions compute, $12.19 total gross, $0 net. Not reconciled to job records.
- GitHub contents API for main and review/07-02-video-codecs; all returned workflow files read. This is a two-ref inventory, not all branches.
- Actions runs API created=2026-12-01..2026-12-02, per_page=10, returned total_count=1566. Only first ten run metadata records inspected; total includes different workflows, not job attempts or billed minutes.
- Rulesets endpoint returned []; branch protection endpoint returned 403. Required checks cannot be certified from this evidence.

## Main inventory
| Path (.github/workflows/) | Blob SHA | Triggers | Runner / timeout | Job / evidence |
|---|---|---|---|---|
| source-audit.yml | 0620d4f93ff3bccf52945ea89e7b3cba215a9b48 | push, PR, manual | ubuntu-latest / 5m | verify: Python tests and eight source/phase checks; job-local tree cache; checkout pinned; no artifact upload |
| control-browser.yml | 4933c51a5d7671ceae835b42ec7495003b41fbe8 | PR paths project-control/** or own workflow, manual | ubuntu-24.04 / 15m | browser: Python 3.12, Playwright 1.51.0 Chromium, screenshot artifact always, retention unspecified; actions use version tags |

## Development ref inventory
review/07-02-video-codecs. All listed workflows have contents:read. All have push and PR triggers; no concurrency identified in inspected excerpts. Exact path filters and full job scripts must be cross-checked before changes.
| Workflow | Job(s) | Timeout minutes | Manual | Artifact retention observed |
|---|---|---|---|---|
| android-foundation | build | 25 | yes | 14d |
| architecture | validate | 5 | no | none observed |
| central-events | validate | 5 | no | none observed |
| central-recovery | validate | 5 | no | none observed |
| central-state | validate | 5 | no | none observed |
| core-contracts | validate | 5 | no | none observed |
| dependency-security-verification | verify | 30 | yes | 14d and 7d |
| display-negotiation | negotiation | 5 | yes | none observed |
| five-apps | host | 5 | yes | none observed |
| oem-coexistence | host | 5 | yes | none observed |
| phase02 | host, probe | 10+15 | yes | 14d |
| session-model | synthetic-session | 5 | yes | none observed |
| source-audit | verify | 5 | yes | none observed |
| usb-probe | build-probe | 15 | yes | 14d |
| viewport-model | viewport-model | 5 | yes | none observed |

16 jobs; summed configured timeouts 150 minutes, NOT measured consumption. All ubuntu-24.04 except source-audit ubuntu-latest. Android foundation invokes strict dependency verification for Lab/Road assemble, lint and unit tests. Security verification explicitly uses clean GRADLE_USER_HOME; preserve clean verification independently of cache optimization. OEM coexistence also runs display-negotiation tests; phase02 and usb-probe both set up SDK; these are potential overlaps, not permission to remove checks. Main browser workflow uses mutable action tags; review pinning separately.

## Measured sample (job wall time, not billed minutes)
All attempts returned via jobs?filter=all, except main run inspected via jobs endpoint (attempt 1).
| Run ID | Job IDs | Outcome | Job durations seconds |
|---|---|---|---|
| 46803178222 | 143194499610 | success | 16 |
| 46731965639 | 142945471016 | success | 19 |
| 46732159809 | 142946175409 | failure | 3 |
| 46732173826 | 142946225896,142946753378 | both failure | 2,3 |
| 46732173991 | 142946226423,142946735227,143184017633 | all failure | 3,3,3 |
| 46732174114 | 142946226419,142946226910,142946782326,142946782904 | all failure | 3,3,3,5 |

12 jobs, 66 seconds total observed job wall time; 2 successes, 10 failures. Nonrepresentative sample selected to illustrate duplication/retry; do not extrapolate. No billing rounding or queue time included.
Source Audit runs 46732159809 (push) and 46732173826 (PR) share head SHA 69028d14e797d008b2490186aa0638ab8fabcbab; PR merge inputs can differ, so verify equivalence before deduplicating. Session model repeated failure three attempts; diagnose failure logs before further reruns. Main successful run 46803178222: verify source commits 5s, architecture inventory 3s, total job 16s. See https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46803178222 and other run IDs at same path.

## Remaining acceptance blockers
1. Enumerate all relevant active branches and exact workflow definitions at immutable commits, including dependencies and filters; document branch scope.
2. Paginate full run list, then all job attempts and artifacts, deduplicate job IDs; calculate baseline per validated revision and by event, runner and workflow. Reconcile time window and billing export; distinguish wall time from billing.
3. Obtain owner-provided branch protection / required checks and retention policies; rulesets empty does not prove no required checks.
4. Diagnose failures using job logs. No CI-02 acceptance, no trigger or cache changes until baseline and gates are reviewed.
5. Record unresolved evidence, preserve existing tests and strict verification; do not change original product progress denominator.

Next: continue CI-01 with paginated collection and protection evidence. No claims of savings or compatibility.

## Follow-up evidence — 2026-12-02
Runs API returned 1567 records at collection time (one more than the earlier snapshot). First ten pages, 100 records/page, were inspected; page 11 returned zero despite total_count. Filtered GitHub results are capped at 1000; partition the UTC creation window before full reconciliation. Independent time-window counts: Dec 1 00:00:00–11:59:59Z 155; Dec 1 12:00:00–23:59:59Z 1410; Dec 2 00:00:00–03:35:00Z 2. These counts are not a full job inventory.
| Page | Push | PR | Success | Failure | Within-page same-workflow/head-SHA groups with both events |
|---|---:|---:|---:|---:|---:|
|1|79|21|89|11|8|
|2|67|33|100|0|11|
|3|45|55|95|5|22|
|4|88|12|99|1|11|
|5|77|23|99|1|19|
|6|58|42|100|0|21|
|7|33|67|100|0|21|
|8|24|76|100|0|16|
|9|43|57|96|4|26|
|10|56|44|86|14|31|
|Total|570|430|964|36|186 page-local counts|
The 186 sum is not a unique repository-wide duplicate count; groups may cross pages. Same head SHA does not establish equal PR merge input. Page boundaries were distinct in observed responses, but no globally persisted ID set yet. These are run conclusions, not individual job attempts.

### Targeted successful timing sample
Two successful runs per selected workflow from page 3; all attempt jobs returned, seconds based on job start/end.
| Workflow | Run ID | Job IDs | Total seconds | Slow steps |
|---|---|---|---:|---|
| Android foundation | 46711375615 | 142871479818 | 144 | strict Gradle assemble/lint/test 129s |
| Android foundation | 46710500724 | 142868332023 | 152 | strict Gradle assemble/lint/test 135s |
| Dependency Security Verification | 46711375512 | 142871480137 | 195 | committed metadata verification 112s; regenerate evidence 60s |
| Dependency Security Verification | 46710500564 | 142868332283 | 258 | committed metadata verification 153s; regenerate evidence 81s |
| USB feasibility probe | 46711375335 | 142871478851 | 30 | compile/rebuild/test/sign/verify 23s |
| USB feasibility probe | 46710500506 | 142868331883 | 33 | compile/rebuild/test/sign/verify 15s |
| Phase 02 consolidated feasibility | 46722229934 | 142910453276,142910454337 | 32 | probe APK build 17s |
| Phase 02 consolidated feasibility | 46721770829 | 142908809740,142908809998 | 36 | probe APK build 21s |
Totals: 8 runs, 10 jobs, 880 seconds (14m40s). Means per run: security 226.5s; foundation 148s; phase02 34s; USB 31.5s. Targeted sample, not population estimate; job time is not billed minutes. Security verification's intentionally clean environment must be maintained. Prefer trigger deduplication before changing clean verification. See each run at https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/<run-id>.

### Failure investigation
Log download attempts for jobs 142946175409, 142946753378, 143184017633, 142946782326 and 142946782904 returned HTTP 404 BlobNotFound. Direct jobs REST URL was rejected by connector allowlist. Failure cause remains unknown; do not infer quota or source-code defects from short failed durations. No reruns requested.

### Status and next steps
CI-01 remains IN PROGRESS; 0/10 accepted. Split time windows below API cap and persist unique run/job IDs; sample expanded but full per-attempt baseline, branch inventory, artifact data, required checks and billing reconciliation outstanding. Need branch-protection evidence from owner or authorized endpoint. No workflow, cache, protection or billing changes; no measured savings. Next collect complete run metadata with stable UTC bounds and map active refs, then obtain job/attempt coverage. Do not change triggers before required-check review.

## Complete bounded run metadata inventory — 2026-12-02 03:35 UTC
Fixed creation window 2026-12-01 00:00:00Z through 2026-12-02 03:35:00Z inclusive. Partitions returned 155 (00:00–11:59:59 Dec 1), 770 (12:00–15:59:59), 640 (16:00–19:59:59), zero (20:00–23:59:59), and 2 (Dec 2). All 18 nonempty pages matched expected lengths. 1567 rows, 1567 unique run IDs. Raw metadata preserved in [CI-01-RUN-INVENTORY-2026-12-02.csv](CI-01-RUN-INVENTORY-2026-12-02.csv), commit b826f5712a0633fad037aac3e280f3a7a39fcfef; read-back verified 1567 unique valid IDs, blob cf62a129d4be29b51baa5dbcbb3fa7c60934f1f9. This is a bounded run inventory, not a full job-duration or billing export.
- Events: 831 push, 736 pull_request.
- Latest conclusions: 1508 success, 59 failure (96.23% success).
- 48 distinct recorded head branch names; historical branches may no longer exist.
- 5 runs with run_attempt > 1; sum of latest attempt counters = 1573. Not a job-attempt count.
- 409 distinct (workflow name, head SHA) groups contain both push and PR, comprising 841 runs (53.67%). Candidate overlap, not validated duplication or estimated savings. PR merge SHA, base, inputs and required checks must be compared before changes.
| Workflow name as returned | Runs |
|---|---:|
| Source audit | 521 |
| Phase 02 consolidated feasibility | 206 |
| USB feasibility probe | 144 |
| Session model feasibility | 117 |
| Five app feasibility | 93 |
| OEM coexistence feasibility | 86 |
| Display negotiation feasibility | 80 |
| Viewport feasibility model | 76 |
| Dependency Security Verification | 69 |
| Android foundation | 68 |
| Architecture contract | 29 |
| Core contracts | 21 |
| Central state | 19 |
| Central events | 17 |
| Central recovery | 15 |
| DRIVELINK Control browser acceptance | 5 |
| .github/workflows/dependency-security-verification.yml | 1 |
| Total | 1567 |
Top recorded branches: task/02-08-feasibility-gate 362 runs; task/04-09-ci-hardening 289 runs (together 651, 41.54% of inventory). Prioritize these for job-level and workflow evidence. The workflow-path label is kept separate in the raw inventory; name normalization needs verification.
### Acceptance status
Run metadata inventory for fixed period: complete. Job durations, full attempt/job ID coverage, artifact retention/size, active-ref workflow inventory, branch protection and owner billing reconciliation remain incomplete. CI-01 stays open; 0/10 accepted. No changes to workflows or security settings and no savings claimed. Next: collect detailed job evidence for highest-volume branches, then full job inventory and required checks.

## Matched Push/PR timing sample for highest-volume branches
Date: 2026-12-02. Source: verified fixed-window run CSV. For task/02-08-feasibility-gate: 362 runs, 346 successful, 16 failed, 123 push and 239 PR; 81 same-workflow/head-SHA groups include both events (162 runs); 75 groups have a successful run for each event. For task/04-09-ci-hardening: 289 runs, 279 successful, 10 failed, 96 push and 193 PR; 85 groups include both events (170 runs); 81 groups have a successful run for each event. Combined 332/651 records (51.00%) in overlap candidate groups. Selection: latest successful pair per chosen workflow in each branch, same workflow name and recorded head SHA, one successful push and one successful PR. This does not establish equal checkout/merge SHA or test inputs.
| Branch / workflow | Push seconds | PR seconds |
|---|---:|---:|
| Hardening / Dependency Security Verification | 194 | 248 |
| Hardening / Android foundation | 154 | 127 |
| Hardening / Source audit | 15 | 14 |
| Hardening / USB probe | 28 | 29 |
| Hardening / Phase 02 | 23 | 36 |
| Feasibility / Phase 02 | 37 | 42 |
| Feasibility / Source audit | 24 | 23 |
| Feasibility / USB probe | 21 | 18 |
| Feasibility / Session model | 5 | 6 |
| Feasibility / OEM coexistence | 10 | 12 |
| Feasibility / Display negotiation | 5 | 6 |
| Feasibility / Five apps | 5 | 7 |
| Feasibility / Viewport model | 6 | 7 |
| Total | 527 | 575 |
26 runs in 13 matched pairs, 30 unique successful jobs, summed job wall duration 1102 seconds (18m22s). Hardening 868s across 12 jobs; feasibility 234s across 18 jobs. Hypothetically omitting only the sampled push side would avoid 527s (47.82% of sampled job wall time), but this is arithmetic only, not a safe optimization decision, measured saving, billing estimate or population extrapolation. Protect PR merge validation, direct protected-branch pushes, release checks and clean dependency verification. All selected jobs were returned by filter=all with count matching returned records. CSVs read back and verified:
- [Hardening sample](CI-01-PAIRED-JOBS-HARDENING.csv): commit 96023d8d74af8529fb04fa315e5133b4cadfc214; blob 1ca263060228413ab6b2e9dc42af5e0121b26e58.
- [Feasibility sample](CI-01-PAIRED-JOBS-FEASIBILITY.csv): commit 4a9003cf3d2edd449eeed33e76b5078f53fabf32; blob 93470a8954552ed505f80e8c43d8b3bad9b988dc.
CI-01 remains open: sampled job timing only, not full historical job coverage. Next: retrieve branch-protection required checks from authorized source/owner; inspect checkout/merge SHA and workflow definitions at sampled immutable refs before selecting trigger design. Full job/attempt and billing reconciliation, artifact inventory and active branch scope remain outstanding. No workflow changes or realized savings.

## Branch protection and actual checkout equivalence — 2026-12-02
GET branches/main at SHA 4f1fc63afc7c6c4b7627751fff780dd516097456 returned protected=false, protection.enabled=false, required_status_checks.enforcement_level=off, contexts=[], checks=[]. GET rulesets?includes_parents=true returned []. Detailed branch protection and required_status_checks endpoints returned 403. Encoded nested branch names rejected by connector URL validation; no conclusion for stacked branches. Main appears unprotected in available metadata; owner should verify settings and approve required-check policy before trigger changes. No protection mutation performed.

Run metadata for selected pairs confirmed same workflow ID and head SHA but distinct check suites. Successful job logs were downloaded and actual checkout SHA extracted from git log -1 --format=%H. GitHub commit endpoint then confirmed actual Git tree SHA:
| Workflow | Push run / job | PR run / job | Push checkout SHA | PR merge checkout SHA | Common tree SHA |
|---|---|---|---|---|---|
| Dependency Security Verification | 46709442030 / 142864576926 | 46709453450 / 142864617235 | 5d59fb6ae450f4daf45f269e25afc02c6c0b0a48 | 3b14cfc0a59baad8ad297eba6c6633741f37d6e8 | 62f956fa75ecfd6796cd9b24eb48ba413be57563 |
| Android foundation | 46709441919 / 142864576504 | 46709453524 / 142864617317 | 5d59fb6ae450f4daf45f269e25afc02c6c0b0a48 | 3b14cfc0a59baad8ad297eba6c6633741f37d6e8 | 62f956fa75ecfd6796cd9b24eb48ba413be57563 |
| Phase 02 consolidated feasibility | 46686908883 / 142783272514,142783272991 | 46686927096 / 142783335228,142783335736 | c650f4eeb48b0e1d020820147a45cdefdca3a187 | 0298fee48e3586ca663c05f7cd84353c4e8974df | 9881559781351679463d290dab1785f634f187c7 |

PR #33 merge parents e83d44b93692e3c4e7e73ce041d2597105ab3cc7 and 5d59fb6ae450f4daf45f269e25afc02c6c0b0a48; base task/04-08-usb-gate. PR #16 merge parents c9e5feda12116ea4758f1a26a90dc931180997de and c650f4eeb48b0e1d020820147a45cdefdca3a187; base task/02-07-five-apps. Actual checkout commit differs but identical Git tree is established for these three workflow pairs (eight jobs). Do not extrapolate to all 409 candidate groups. Event payload, SHA/ref-dependent code, environment, permissions, external inputs and provenance may still differ. Preserve PR merge validation especially for stacked branches. Use PR as candidate authoritative gate, keep integration/protected branch push and release checks, and evaluate safe scoped cancellation; design only, no changes authorized here. Next: inspect exact workflow/script inputs and collect remaining job inventory; owner verify protection and billing. CI-01 open, 0/10 accepted. No realized savings.

## Immutable workflow/input and artifact review — 2026-12-02
Read full workflow YAML at actual push checkout SHAs (not moving branch heads). All three use push and pull_request with identical path lists for the two events, plus workflow_dispatch. All use contents:read and checkout SHA 3d3c42e5aac5ba805825da76410c181273ba90b1 with persist-credentials:false. No concurrency or event-dependent job condition in these three definitions. Earlier observations about missing path filtering apply to main Source audit, not these three workflows.

| Workflow | Immutable checkout | YAML blob | Trigger paths |
|---|---|---|---|
| dependency-security-verification.yml | 5d59fb6ae450f4daf45f269e25afc02c6c0b0a48 | 3c5a45a3d6cb58ed869168c316b560c6ab77092e | android/**; feasibility/usb-probe/setup-sdk.sh; own workflow |
| android-foundation.yml | 5d59fb6ae450f4daf45f269e25afc02c6c0b0a48 | dd0369376ce029a4e53adde02a8611284773e371 | android/**; feasibility/usb-probe/setup-sdk.sh; PHASE_03_ARCHITECTURE_REPORT.md; PHASE_04_USB_REPORT.md; own workflow |
| phase02.yml | c650f4eeb48b0e1d020820147a45cdefdca3a187 | 136fc375cd22b65d4c92051a4ae8ebb4b001dde9 | feasibility/**; tools/**; references/**; PHASE_02_FEASIBILITY_REPORT.md; own workflow |

Security workflow intentionally isolates GRADLE_USER_HOME, downloads signed Temurin JDK and checksum-pinned Gradle 8.10.2, executes tampered-JDK negative control, checks committed metadata SHA256, runs strict Lab/Road assemble/lint/unit tests with refresh-dependencies, regenerates verification metadata offline with no build cache and rerun-tasks, compares coverage, restores committed metadata, checks git diff, and uploads evidence. Android foundation uses runner JDK 17, pinned Gradle distribution checksum, strict build, checksum negative control, variant validation and APK signatures. Although both execute the same six Gradle task names, their JDK provenance, clean-cache policy, negative controls and evidence differ. Do not merge or remove either independent security gate merely because task names match. Phase02 executes tools, five feasibility suites, integration, and diagnostic APK build/rebuild with stale-class removal, key consistency and SHA256 evidence.

Static scan of 13 file/ref instances (12 distinct paths) found no direct references matching GITHUB_EVENT/REF/SHA/HEAD_REF/BASE_REF/RUN/ACTOR/WORKFLOW, github event/ref/sha contexts, or git rev-parse/describe/log/show/branch. At hardening ref: android/app/build.gradle.kts, android/build.gradle.kts, android/settings.gradle.kts, android/quality.py, android/test_dependency_coverage.py, android/test_verify_variants.py, android/tests/test_quality.py, android/verify_dependency_coverage.py, android/verify_variants.py, feasibility/usb-probe/setup-sdk.sh. At feasibility ref: feasibility/usb-probe/setup-sdk.sh, build.sh, verify_apk.py. setup-sdk.sh blob identical (01ae4aa428d0d982e17f3be51caf7a1099155a7c). verify_variants.py reads ANDROID_SDK_ROOT (line 36); verify_dependency_coverage.py uses external HTTP dependencies. This was a text-pattern scan, not proof of transitive equivalence; feasibility Python suites, Gradle plugin internals, runner image, external downloads, event permissions, and signing/provenance can differ. No execution equivalence claim.

### Actual artifact metadata (six selected runs)
| Run | Artifact ID | Name | Bytes | Expired | Retention configured |
|---|---|---|---:|---|---|
| 46709442030 | 15521515398 | independent-dependency-coverage | 29734 | no | 14d |
| 46709453450 | 15521390603 | independent-dependency-coverage | 29733 | no | 14d |
| 46709441919 | 15522245436 | drivelink-foundation-lab | 13939 | no | 14d |
| 46709453524 | 15521790532 | drivelink-foundation-lab | 13939 | no | 14d |
| 46686908883 | 15511090656 | drivelink-phase02-usb-probe | 15260 | no | 14d |
| 46686927096 | 15511105687 | drivelink-phase02-usb-probe | 15257 | no | 14d |

All six artifact digests are distinct, including both equal-size foundation ZIP artifacts. Combined 117862 bytes; no content comparison performed. Identical Git trees therefore do not establish byte-identical artifact archives. Different archive metadata or generated content may account for differences. Preserve both evidence sources until policy and contents are reviewed; no deletion or reuse based on size/hash assumptions. Artifact digest refers to uploaded archive, not necessarily inner APK. Sample does not establish total storage or cost.

### Decision and remaining CI-01 gates
Prioritize safe trigger design over weakening clean security verification. Preserve existing path filters and full checks on high-risk/integration/release revisions. Confirm main and stacked branch protection and required-check policy with owner, and compare actual event behavior before any implementation. Full job/attempt and artifact inventory across 1567 bounded runs remains incomplete; no complete billing reconciliation. CI-01 remains in progress (0/10 accepted); no workflow, security, storage or billing changes. Next collect full job data using paginated API in bounded batches or a read-only authorized collector; verify evidence coverage, then review CI-02.

## Read-only evidence collector — approved and merged
PR [#57](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/57), reviewed head 94383c731a8a459e6a50e9093225fffa8268c10a, merged with owner approval at 17ced6aa387856ad9740ae46b22c35edb0d3c2a7. Read-back from main confirmed tools/collect_ci_evidence.py blob 88b1358b6267888caab9ccb21129b153c31d281b and tools/test_collect_ci_evidence.py blob 5ef96971eb690c1d14dbb2470e05fd5e656f1a6d. Source audit run [46804926312](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46804926312) completed successfully; job 143200413719 logs show all 16 new collector tests and 95 total tests passed. Non-failing ResourceWarning emitted in mocked HTTPError test (implicit cleanup); follow-up should explicitly close HTTP errors and test cleanup. No live full collection claimed.

Run from repository root with Python 3 and an existing authorized read-only GH_TOKEN supplied locally in the environment (never paste token into chat, source files or logs):
```sh
python3 -m unittest discover -s tools -p 'test_collect_ci_evidence.py' -v
python3 tools/collect_ci_evidence.py --repo hp8crn9vmd-code/DRIVELINK --runs docs/ci/CI-01-RUN-INVENTORY-2026-12-02.csv --out ci-evidence-2026-12-02
```
Output directory must not exist. The collector performs GET-only requests, uses filter=all, validates counts/IDs/attempts and records partial failures with nonzero exit. Review summary.json and jobs.csv before publication; observed seconds are not billing. A live authorized runtime is not available through the current connector: it can retrieve individual job pages but cannot execute repository Python or dispatch workflow runs. API quota must accommodate at least 1567 job requests plus pagination/retries. Do not expose credentials or incur Codespaces charges to collect evidence. Next engineering increment: resumable bounded batches, explicit successful/unprocessed run ledger and HTTP resource cleanup; then execute using authorized read-only runtime and reconcile all 1567 run IDs. CI-01 remains open; no workflow configuration changes or savings.

## Collector hardening merged and first bounded live batch — 2026-12-02
PR #58 merged with owner approval at aefdab75ea3dc6c01380d4caf4f502701e5670f1, expected head 217de2f7241e3f64e57e77d9c0c3ddab2fa29f43. Source audit run 46805328711 passed 103/103 tests including 24/24 collector tests (eight new); earlier ResourceWarning absent in inspected log. Main readback: collector blob 385ecdcc3f012865151aea9762319055bba6c486, test blob 8da1576925fdf304d419febbc156aef4e3405fd9. SQLite checkpoints, bounded batches and resume are now merged. This verifies tests, not a live Python collector execution.
First chronological batch of 15 run IDs retrieved via authorized GitHub connector GET jobs?filter=all (not the Python process). All response counts and run/job identities checked. 17 unique jobs, all successful; total observed job duration 1030 seconds (17m10s). Run IDs: 46571013895, 46571013916, 46571018487, 46571018555, 46571018589, 46571018596, 46592532749, 46592534694, 46592541318, 46592541337, 46592541409, 46592541482, 46592729515, 46592729565, 46592737265. Zero-job responses: 46592532749. A zero-job run is not proof of successful workflow execution. CSV [CI-01-JOB-BATCH-001.csv](CI-01-JOB-BATCH-001.csv), commit bf2d5c73f01cb7a59002db6f033fe6bc9e39d841, readback blob c5b69cf4b1ba74969af6ac56af5e5fd8eb0770bb. Batch coverage 15/1567 (0.96%); earlier targeted samples are separate and must not be summed without ID deduplication. Remaining 1552 run IDs in sequential ledger. No billing reconciliation or realized savings.
Updated CLI: python3 tools/collect_ci_evidence.py --repo hp8crn9vmd-code/DRIVELINK --runs docs/ci/CI-01-RUN-INVENTORY-2026-12-02.csv --out ci-evidence-2026-12-02 --batch-size 100 ; subsequent calls append --resume. Exit 1 means incomplete batch or failure; inspect ledger. Local execution requires read-only authorization, or separately approved dedicated GitHub Actions collector workflow with actions:read, contents:read, standard public runner, bounded API quota and no changes to existing CI gates. The current connector cannot directly execute the Python CLI. CI-01 remains open, 0/10 accepted.

## Live workflow approved and merged — 2026-12-02
PR [#59](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/59) merged with owner approval at 1c624c3d9af9a2670c89c5f3ba6c24c372a82e92, reviewed head 413e360c39c33940d3fe605a1aa7d55e9ea4cf7f. Main read-back confirmed .github/workflows/ci-evidence.yml blob a63262166ec4553e77ef3dbddcaae210001071c9. Both PR checks passed: Source audit 46805774148 and CI evidence collection 46805774299. Job 143203303857 logs report 24 collector tests passed, 25/25 requested runs completed, 29 jobs, no failed or pending runs, zero unknown durations, 1788 observed job seconds, complete=true and billing_reconciled=false. Artifact 15568523503 (ci-evidence-46805774299-1), 3924 bytes, digest sha256:b6c708807e492b92dab171ea0751134c01798bc84128e868796c05113eeac53b, present and unexpired at inspection. Artifact contents not independently unpacked. First 25 inventory rows include the earlier 15-run batch; do not add these counts.
Manual workflow: https://github.com/hp8crn9vmd-code/DRIVELINK/actions/workflows/ci-evidence.yml . Select Run workflow on main. Remaining independent inventory shards (offset,count): (25,200), (225,200), (425,200), (625,200), (825,200), (1025,200), (1225,200), (1425,142). Dispatch sequentially, review each run and remaining API allowance, stop on authorization/rate-limit failure or unexpected charges, and retain outputs before seven-day expiry. No cross-run automatic resume or consolidation is implemented. Connector lacks workflow_dispatch operation; no additional live workflow has been dispatched by assistant. No existing CI check changed. CI-01 remains open: full job inventory, historical artifact coverage, required-check verification and billing reconciliation outstanding.

## First manual workflow dispatch — verified 2026-12-02
Run [46806072636](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46806072636), job 143204298420, main, workflow_dispatch, success. Actual collected slice is offset 0/count 100 (not previously suggested offset 25/count 200). Log completed_run_ids exactly match first 100 ordered IDs in fixed inventory CSV. 100/100 completed, 114 jobs, no failures/pending, zero unknown durations, 8118 observed job seconds (135m18s), complete=true for shard only. This replaces overlapping first 25-run and 15-run evidence for sequential coverage, not additive. Artifact 15569580703, ci-evidence-46806072636-1, 9572 bytes, SHA256 36dcb4109082be6f3dce7595ad9293b73737cacb696cad7fa39d1dcbec13ae9a, unexpired at inspection; contents not independently unpacked. Sequential coverage 100/1567 (6.38%); remaining 1467. Revised nonoverlapping shards: (100,200), (300,200), (500,200), (700,200), (900,200), (1100,200), (1300,200), (1500,67). No billing reconciliation, CI-01 still open. Connector cannot dispatch; owner must trigger manual workflow. Preserve artifact outputs before expiry.
