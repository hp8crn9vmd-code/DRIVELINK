# 09.08 — Known and new screen profile integration testing (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #82 revision db870608b26711194bfd6641609101c035632b6b: session 46873051943 passed 433 methods including ten recovery methods; source audit 46873051944 passed 107; consolidated 46873051989 host and probe passed including APK independence and repeat-build. 937 distinct checks.

## Integration acceptance
Ten new file-backed integration methods use the actual VersionedProfileStore, change detection, matching, validation, TrialLedger and recovery implementations with synthetic receiver/phone evidence. Cover initial unknown class through saved snapshot and synthetic PASS, reconnect and revision invalidation, six geometries and distinct same-size model, software/protocol changes, declaration change and conflicting descriptor, failed-first-plan fallback and historical-only persistence, 30 repeated capture/revision updates with two connections and stale-write rejection, V1-to-V2 migration plus backup/restore and fresh preference, partial authenticated salvage then fresh evidence rebuild, restoration of older authentic revision without promoting it to current proof, and eight unavailable/conflicting declaration cases. Expected 443 session methods / 947 distinct checks pending CI. Counts are test methods or synthetic iterations, not actual screens or physical trials.

## Final review findings
1. CaptureScope includes capture_id but TrialReport and TrialLedger currently scope reports to generation/stream/revision only. If those values are reused across distinct capture IDs, a caller-supplied old synthetic PASS can be indistinguishable from a new one. save_validated checks stored/current snapshot scope but does not bind trial evidence to capture_id. Before final LAB closure add explicit capture-bound trial provenance and regression for same-generation/revision distinct captures; no assumption that caller-controlled capture tokens authenticate physical evidence.
2. CapabilityStore compare-and-swap prevents stale expected record revision, but an old snapshot can still be written with a freshly obtained expected revision; capture generations and IDs have no trusted durable monotonic ordering. Do not imply stale-source rejection beyond the verified expected-revision and exact supplied scope gates. Document or enforce a bounded owner contract before closure.
3. Backups can be older but authentic. No independent trusted anti-rollback/deletion anchor, raw damaged-page repair, concurrency-safe live backup, Android key management or device proof. Recovery is offline and non-destructive. No production authorization. Assessing historical hints deliberately does not import historical PASS; fresh trials and the retry owner are separate required gates.

## Status
Phase 09 implemented 8/8; verified 7/8 pending new CI. Final LAB closure requires integrated test verification and review corrections. Original acceptance of locally stored/restored correct compatibility profiles is only demonstrated for the LAB model, not live Android/OEM. Stacked drafts unmerged; formal 8/160 unchanged; D02-01–D02-07 NOT RUN.
