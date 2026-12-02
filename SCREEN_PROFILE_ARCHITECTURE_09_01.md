# 09.01 — Screen profile architecture (offline LAB)
Date: 2026-12-02.

## Prerequisite
Phase 08 corrected revision 9621a561f827ec914362aedf89b39ac14d56c2ec passed 363 session methods / 867 distinct checks. Closure/plan revision 7ad1ccc4f04a8e00a48c9e8db6a8430fba98ae7b source audit 46868606587 passed 107/107. Recovered task 09.01 in PHASE_09_RECOVERED_PLAN.md. Reviewed screen_identity_model, screen_geometry_model, discovery_evidence_model, media_capability_model, configuration_validation_model and SETTINGS_AUDIT.md.

## Architecture
Immutable ScreenProfile schema v1, caller-allocated opaque local 128-bit hexadecimal record ID, independent record revision. CaptureScope tags historical data with local capture ID and generation/revision, not verified screen identity. ID format validation does not guarantee randomness, uniqueness, or allocation provenance; compatibility matching belongs to 09.02. No raw USB/receiver/screen serial fields or stream field. Suppressed local IDs in repr; not encryption or access control. CapabilitySnapshot separates exact receiver LAB resolution/video/audio/touch declarations, preserving PRESENT/EMPTY/CONFLICT/UNAVAILABLE and bounded typed mode sets; declaration provenance fixed to LAB. HistoricalCounter records exact synthetic request, stage, interval and frame count, computes exact rational rate, never physical display FPS. Historical counters must share snapshot capture scope; max 32. RequestedSettings retains independent user/auto intent; it need not match declared modes and never indicates application. No applied or best verified configuration, live measurement, physical identity or activation claim. No storage serialization, database I/O, matching, migrations, recovery, or Android integration yet. Schema version 1 only; unknown versions rejected. No automatic profile correlation or reuse.

## Acceptance
Ten methods expected; 373 session methods and 877 distinct checks pending CI. Phase 09 implemented 1/8, verified 0/8. Formal 8/160 unchanged. Physical gates D02-01–D02-07 NOT RUN; draft PRs unmerged. Next 09.02 compatibility identifiers after verification.
