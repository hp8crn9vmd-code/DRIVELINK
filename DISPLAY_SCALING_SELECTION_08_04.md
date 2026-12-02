# 08.04 — DPI, scaling and aspect ratio selection (offline LAB)
Date: 2026-12-02.

## Verified prerequisite
PR #69 revision 65cd276a17b2ea3f4e2b01289b890a729fd12516: session 46859951981 passed 305 tests including ten resolution selection tests; source audit 46859951921 passed 107; consolidated 46859951926 host and probe passed, including repeat-build and APK independence. Distinct 809 checks.

## Contract
Recompute 08.03 preference from raw inputs. Accept only exact generation/stream/source/viewport-scoped logical density lists and explicit density policy. Logical dp dimensions are source pixels times 160 divided by DPI; both minimum dimensions must be met. Rank permitted values by distance to policy preferred DPI, lower DPI on ties. Missing, conflicting or empty declarations do not invent a density. The source and viewport sizes are synthetic, not physical panel dimensions. Uniform contain-fit uses exact rational scale, floors raster dimensions, centers in viewport-local coordinates, preserves intended aspect ratio within subpixel rounding, and refuses zero raster. Reviewed existing viewport-model plan and display_area_model: their actual permitted/reserved rectangle and revision gates remain separate; no claims of ownership, absolute offsets, input transform or OEM area authorization. This model does not bypass those gates. No Android density application, physical DPI inference, real-world readability guarantee, ranking of alternate video resolutions when density unavailable, or activation. Density policy is a proposed LAB input, not a calibrated production default.

## Acceptance
Ten test methods expected; 315 session tests and 819 distinct checks pending CI. Phase 08 verified 3/8 (37.5%), implemented 4/8 (50%). Formal 8/160 unchanged. Stacked drafts unmerged and D02-01–D02-07 NOT RUN. Next 08.05 FPS and bitrate selection after verification.
