# 08.03 — Optimal resolution selection (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #68 revision cde2ebed11b39ce69bb0be5ad686f3b9cd8951c6: session 46859389423 passed 295 methods including ten filter tests; source audit 46859389335 passed 107 methods; consolidated 46859389398 host and probe passed. Distinct 799 checks, repeat-build and APK independence passed.

## Contract
Original recovered task 08.03. Recompute candidate filter from raw inputs. Accept only explicit generation/stream-scoped LAB viewport dimensions. Conflicting or absent viewport blocks preference. Consider only eligible exact orientations; never rotate or invent formats. Ideal aspect-preserving contain-fit coverage calculated with rational arithmetic. Proposed LAB ranking: maximize viewport coverage, minimize required upscaling (clamped at one), minimize source pixel area when tied, then width/height deterministic tie-break. This favors exact viewport resolution over larger same-ratio sources and favors better aspect fit before upscaling; it is a design choice, not experimentally validated perceptual or resource optimum. Retain every eligible exact candidate at the preferred geometry for later FPS/bitrate and codec tasks. No actual scaling/coordinate transform, DPI, OEM viewport identification, encoder choice, configuration application, activation, thermal/latency or hardware validation. Existing filter limits and resource state are synthetic policy/evidence. No claim of physical fit or universal compatibility.

## Acceptance
Ten new test methods, expected 305 session methods and 809 distinct checks; pending CI. Phase 08 verified 2/8 (25%); 08.03 implemented pending verification. Formal 8/160 unchanged, stacked drafts unmerged, D02-01–D02-07 NOT RUN. Next 08.04 DPI, scaling and aspect-ratio selection after verification.
