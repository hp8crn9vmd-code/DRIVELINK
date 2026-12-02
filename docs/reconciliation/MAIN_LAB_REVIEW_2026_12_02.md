# Main/LAB reconciliation preview — 2026-12-02

Status: REVIEW ONLY; do not merge or certify production. Parent 1 LAB 07027d626056ee2819e2d004aa7b9e9fda5d1417 (PR #92, documentation audit 46884285692 passed); parent 2 main 8e16f7369b54c03cefc09ed358eaa55eb246bc53; common ancestor 0ee980b82fb80b744ae1d3bcf4731f4458dd03ef. Compare at those exact revisions: LAB ahead 447, behind 34. Base-to-main reports 14 changed paths; base-to-LAB reports 274 changed paths. Two overlapping paths README.md and PROGRESS.md; this is path inventory, not proof of absence of semantic conflicts. The preview preserves both parent histories, does not move either original branch. No forced update or merge to main.

## Explicit tree resolution
- Retain the LAB tree as baseline, including all existing application, architecture, feasibility, CI, reference and verification code.
- Carry the 12 main-only added paths: two workflows (ci-evidence and control-browser), five docs/ci files, three project-control files, and two collector/test scripts. Eleven main blobs kept identical; control-browser is deliberately hardened: checkout and artifact upload reuse existing LAB pins, setup-python v5 resolved to a26af69be951a213d495a4c3e4e4022e16d87065 at review; checkout persist-credentials false. No browser test steps removed. Existing Playwright 1.51.0 install and browser package downloads remain separate supply-chain review items; no provenance claim.
- README manually reconciles current LAB status with main's CI-01–10 cost addendum preserved verbatim and separate Project Control milestone. Existing progress file retained byte-for-byte from LAB, including historical statements; main progress copied verbatim into MAIN_PROGRESS_SNAPSHOT.md, retaining original acceptance and tooling milestone. Current status in PROJECT_STATUS.md and ENGINEERING_STATUS_2026_12_02.md takes precedence over obsolete historical entries. No invented original plan archive.
- CI evidence workflow remains restricted to original manual main dispatch / specifically named PR. No manual collector triggered; no billing settings changed. Existing LAB gates unchanged. Browser workflow pins do not constitute transitive dependency verification.

## Main-only blob inventory (pinned main originals)
- `.github/workflows/ci-evidence.yml` a63262166ec4553e77ef3dbddcaae210001071c9
- `.github/workflows/control-browser.yml` 4933c51a5d7671ceae835b42ec7495003b41fbe8
- `docs/ci/CI-01-AUDIT.md` 64029bcee12254ccb7d6e2cc082cfc2a9dfa5cba
- `docs/ci/CI-01-JOB-BATCH-001.csv` c5b69cf4b1ba74969af6ac56af5e5fd8eb0770bb
- `docs/ci/CI-01-PAIRED-JOBS-FEASIBILITY.csv` 93470a8954552ed505f80e8c43d8b3bad9b988dc
- `docs/ci/CI-01-PAIRED-JOBS-HARDENING.csv` 1ca263060228413ab6b2e9dc42af5e0121b26e58
- `docs/ci/CI-01-RUN-INVENTORY-2026-12-02.csv` cf62a129d4be29b51baa5dbcbb3fa7c60934f1f9
- `project-control/ACCEPTANCE.md` e10edad0b70282846f659dfbdab93b7a5ae94f5b
- `project-control/index.html` 044641f2f640f8c240e12fd5f1b05cf1a8ada048
- `project-control/test-browser.py` 2c6f577ca63f6ad7059135ac029625292f57f970
- `tools/collect_ci_evidence.py` 385ecdcc3f012865151aea9762319055bba6c486
- `tools/test_collect_ci_evidence.py` 8da1576925fdf304d419febbc156aef4e3405fd9
- `README.md` 61eb0fdb116f2195774d28b8aea4873277be98f9
- `PROGRESS.md` 3bee76423e9b00807ae023818256dd81b804383b

## Required validation
Verify exact 11 main blobs, unchanged LAB progress, changed-path set and both parent histories. Run applicable Source audit, consolidated host/probe and control browser; inspect test inventory and failures, including newly present collector tests. Do not add repeated tests twice to product count; collector/browser tooling separate. Check CI trigger/required-check coverage before merge; PR preview may not execute main-specific triggers. Verify any required Android/security/full-build gates before integration, not by inference from earlier head. Maintain field gate D02-01 first, no wire traffic until authorized real adapter. Original 8/160 unchanged, physical 0/7, LAB 6/8 in Phase 10. Both original refs must remain unchanged. Any later main/LAB drift requires fresh review. No release, merge authorization, or cost reduction claim.
