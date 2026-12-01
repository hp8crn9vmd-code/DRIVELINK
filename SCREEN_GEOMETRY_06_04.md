# 06.04 — Resolution, orientation and aspect ratio (offline LAB)
Date: 2026-12-01.

## Verified baseline
06.03 at 8a7182e0bc57671f2e021ae483c7941675ba2f06: session #96 (46726870277), audit #558 (46726870049), consolidated #179 (46726870661) all passed. 157 session-suite methods and 628 distinct host/probe checks. Approved original plan remains 8/160.

## Design and scope
MEDIA_DISPLAY_AUDIT.md distinguishes physical panel, receiver frame, permitted viewport, and logical layout. The existing protocol analyzer exposes only a DLS1 declaration in READY/ACTIVE. The new screen_geometry_model.py reads that evidence without changing the session.
- Strict integer dimensions 1..4096, inherited from DLS1 only; not a hardware limit.
- Landscape, portrait and square describe the declared frame shape, not physical orientation or rotation.
- Exact reduced width:height pixel-count ratio via integer GCD. No rounding, preset snapping, dimension transposition or unsupported mode selection.
- Pixel count uses exact integer multiplication; no memory, performance or display allocation claim.
- Physical panel size/orientation, rotation degrees, pixel aspect ratio and permitted viewport remain unknown.
- No frame exposed before a complete valid declaration, after terminal or inconsistent state, or for mismatched generation. Prior snapshots are historical and must be refreshed.
- No renderer, stretching correction, scaling, rotation, cropping or Android display changes; exact geometry is a prerequisite for later layout design, not proof of rendering behavior.

## Acceptance and limits
Ten methods cover common and nonstandard ratios in both directions (including 4:3, 5:4, 16:9, 16:10, 18:9, 19.5:9, 20:9, 21:9, 32:9 and 2560:1080), square and extreme bounds, 16,384 grid combinations with exact ratio invariants, invalid input, evidence separation, fragmented declaration, terminal/corrupt state, reconnect and read-only analysis. Expected 167 session-suite methods and 638 distinct aggregate checks; CI pending. Subcases are not counted as distinct methods.

Actual receiver and panel geometry, allowed OEM area, pixel aspect ratio, orientation and rendering tests require hardware evidence. No support claim for any particular physical display. Physical gates D02-01 through D02-07 NOT RUN; full master plan archive missing. No production integration, merge or formal advancement.
