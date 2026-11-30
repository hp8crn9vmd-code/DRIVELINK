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
