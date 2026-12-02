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
