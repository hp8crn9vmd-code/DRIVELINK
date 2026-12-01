# 02.04 — Offline viewport feasibility

Status: host-only model; actual screen/USB evidence deferred. Based on MEDIA_DISPLAY_AUDIT.md (01.06), SETTINGS_AUDIT.md (01.07), and the phase-02 deferral record. No reference code imported.

The target Honda e:NS1 15.1-inch portrait panel is a physical-size description, not a measured resolution, touch domain, or allocated CarLife region. The model uses an explicitly synthetic 1000x1800 canvas with top/bottom reserved strips as a split-screen illustration, not actual Honda geometry. Other fixtures: landscape 1280x720, ultrawide 1920x540, square 600x600, and multiple regions. These are test values, not supported device profiles.

## Contract
- Keep optional physical-panel dimensions, receiver canvas, explicitly permitted rectangles, reserved rectangles, logical UI dimensions and rendered content distinct. No automatic permission inference from physical dimensions or aspect ratio. All regions use the same canvas coordinate domain; actual receiver-to-canvas transform must be established separately.
- Choose permitted rectangle maximizing usable rendered area, with deterministic ties; reject candidates intersecting OEM reservations. Do not merge regions or guess permission for a smaller subregion. If no valid candidate, return unavailable.
- Fit using exact rational aspect ratio, floor raster dimensions (less than one pixel per axis), center content. No stretch, crop or OEM overwrite. Logical resolution is supplied, not negotiated; automatic codec mode selection belongs later. Rotation explicitly supplied, never inferred from physical dimensions. Screen orientation classification derives from viewport only.
- Map receiver pixel centers within rendered rectangle to logical pixel indices for 0/90/180/270-degree rotation. Reject letterbox, outside coordinates, and stale generation/revision. This is a mathematical mapping, not physical touch calibration or Android injection. Gesture cancellation and concurrent lifecycle integration remain later.
- Model bounds 16384 pixels, 32 regions are synthetic safety limits, not hardware capability. No network, Android, USB, codec or real display.
- Deterministic unit tests and 500 seeded randomized geometry cases; run with python3 -m unittest discover -s feasibility/viewport-model -p 'test_*.py' -v.

## D02-04 — deferred physical gate
Obtain actual receiver/firmware, permitted negotiated canvas, region boundaries, orientation, actual displayed geometry and touch mapping from authorized stationary test. Preserve OEM controls. Unknown permission remains unavailable. Record requested/supported/applied/measured separately. No assumption of physical fullscreen, no forced resizing or firmware modification. Compare captured observations to model; revise bounds/transform with evidence. This task stays pending field acceptance. No progression credit. Separate fullscreen feasibility in 02.05 remains pending.

## Offline verification record — 2026-12-01
- PR #12 synchronized with 02.03 via abba5f7d61e8119d8be877d0846e7e4720e606ac.
- Exact integer aspect fitting and streaming candidate selection preserve rational reference results; integer pixel-center touch mapping preserves all four rotation transforms.
- Unknown OEM reservations return unavailable; explicit reservations_known=False revokes the current layout on a newer revision. The default True is for existing synthetic fixtures only: production adapters must explicitly establish reservation evidence, never infer it from an empty list. Invalid detach identities are rejected.
- Verified head c0edfd94fa52e019bbe61caf8d4351be9f25ab69, synthetic merge 657c3dd: viewport run #17 (46665706871) passed 52 tests in 0.331s; source audit #269 (46665706148) succeeded. Coverage includes 2000 random fit cases, 4000 attempted random rotation cases (unrepresentable fits skipped), 1500 reservation cases, 1000 layout revisions, 500 session replacements and small-canvas exhaustive touch checks.
- CI follow-up 5c7c3b5506d45cc4f3b232620f59207f297efe3e pins Ubuntu 24.04 runner family and checkout Node24 commit, logs Python version and treats Python warnings as errors. Exact runner image and Python patch version remain unpinned; follow-up CI pending at writing.
- Test suite elapsed time is not a performance benchmark. No concurrent Android lifecycle, real receiver geometry, touch calibration, full-screen authorization or physical OEM coexistence established. D02-04 remains deferred; approved project progress 8/160 (5%). Keep PR draft and unmerged.
