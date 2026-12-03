# 19.03 — Screen geometry compatibility / LAB candidate

Parent 775b41e0f5ecc1a599f1d13698bed368b332f081 (19.02 documentation) passed source 47061818580, session 47061818589 and consolidated 47061818469. Physical tests deferred by owner. No production adapter, actual receiver pixels, display negotiation or touch dispatch.

## Runtime finding and correction
Kotlin CarInterface previously iterated an unbounded reserved-region list, while the independent Python viewport fixture contract already limits regions to 32. Introduce the same LAB reservation count ceiling at CarInterface; oversized direct evidence is INVALID (when reservations known and current), and PortraitLayoutOwner advances the observation revision, drops the grant without copying or traversing oversized input, clears layout cache, and returns NO_GRANT until fresh acceptable evidence. A stale or repeated observation cannot restore authority. This is a software work budget, not a statement about vehicle limits. No new permissions, dependencies or ROAD changes. No change to existing 8192 logical-area bound.

## New executable regression
Four JUnit methods in ScreenMatrixTest:
- 3168 parameter combinations: 11 aspect fixtures (4:3, 5:4, 16:9, 16:10, 18:9, 19.5:9, 19.5:10, 20:9, 21:9, 32:9, square), two orientation orders, two scales, split/full grants, two text directions, font 100/150/200, three motion values, fresh/stale. Square duplicates are deliberate; combinations are not distinct devices. Check all five tiles and content remain inside grant, avoid OEM reserved zones and overlap, fit minimum logical target, half-open tile boundary hits and YouTube preview only with fresh parked fixture. Too-small grants fail closed, never actual projection.
- 484 aspect-fit combinations from source and destination fixtures and swapped orientations; verify containment, integer aspect rounding and centering.
- Exact 32 vs 33 reservations, including an oversized list that throws if traversed; reject without traversal, clear old grant, reject replay, require fresh revision.
- 1000 alternating portrait/landscape grant revisions, stale rejection, unknown motion and final detach. This tests geometry replacement, not actual receiver rotation or touch dispatch.
CI pending; prior independent Python viewport suite already covers rotation 0/90/180/270 and pixel-center mapping; no new actual rotation measurement. Geometry units here are synthetic logical dp, not physical pixels or density. 

## Deferred acceptance
Physical canvas, permitted/reserved rectangles, actual receiver orientation/resolution, touch calibration and performance must be measured using reviewed real adapters and D02-03/04/05 evidence; do not infer resolution from the Honda panel diagonal. Record unsupported modes as unknown or unsupported with evidence. No task credit until scoped LAB CI passes; physical 19.03 acceptance remains deferred. Formal 8/160; field 0/7. 
