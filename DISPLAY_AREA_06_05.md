# 06.05 — Available display area discovery (offline LAB)
Date: 2026-12-01.

## Verified baseline
06.04 at 9f7101edb5acc0e5b7ca122e6898892ffb3f4da7: session #99 (46727557895), source audit #564 (46727557811), consolidated #182 (46727557930) all passed. 167 session-suite methods and 638 distinct host/probe checks.

## Contract
Reuse the existing viewport-model Evidence, Size and Rect contracts, rather than inventing a second coordinate domain. The new model accepts explicit synthetic receiver-canvas region evidence only.
- UNKNOWN for missing evidence or unknown OEM reservations; no selectable rectangle.
- NO_CANDIDATE if explicit evidence yields no reservation-free candidate; not proof that no other region could ever be authorized.
- AVAILABLE for at least one explicitly permitted, reservation-free rectangle.
- INCONSISTENT for incorrect evidence type or mismatched generation/revision.
- Reject entire candidate if any OEM reservation intersects it. Adjacent boundaries do not overlap. Never trim, merge, extend or infer permission from physical panel size, video dimensions, orientation or touch observations.
- Exact duplicate candidates collapse. Stable order and deterministic largest individual candidate (by area, then position and dimensions). No union area claim, no rendering or aspect-fit selection.
- full_canvas_candidate only indicates an explicit candidate covering the synthetic receiver canvas; it is not a physical fullscreen entitlement.
- Serialized AreaOwner clears current evidence on generation replacement, detach or a newer missing/inconsistent update. Older generation/revision updates cannot overwrite current evidence. Historical snapshots must not be reused as authority.
- Existing viewport bounds of 16384 pixels per dimension and 32 regions per tuple are fixture limits. No hardware support inference.

## Verification
Ten new viewport-suite acceptance methods: unknown evidence; split canvas; intersecting reservations; explicit full canvas; non-merging; duplicate handling; 1,000 seeded cases with independent pixel-set overlap oracle; dynamic revisions; generation replacement/detach; invalid evidence and bounds.
Expected 648 distinct aggregate host/probe checks if consolidated CI passes. Session suite is unchanged (167 methods). No new dependencies. No live receiver integration, no actual screen area acquisition, no runtime rendering or OEM control changes.

## Remaining gates
D02-01 through D02-07 remain NOT RUN. In particular D02-04/D02-05 require receiver-specific coordinate, authorized region, reservation and fullscreen evidence. The illustrative 1000x1800 split is not measured Honda e:NS1 geometry. Actual receiver adapter and lifecycle integration remain unimplemented; full original master plan archive unavailable. No merge or formal advancement; approved 8/160 unchanged.
