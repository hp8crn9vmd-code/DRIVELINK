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


**19.03 LAB verification checkpoint — 2026-12-03:** [PR #168](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/168), exact verified runtime head `f172537b0050085265f5d18f23d68ab8c9f19049`: [Source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47062291110), [Android foundation](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47062291121), [Dependency security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/47062291107) all passed. Both strict Gradle builds executed 90/90 tasks, Lab/Road unit-test, lint, assemble tasks passed; compiled manifest, package/permission, variant marker, ROAD R8 and DEX gates passed. 542/542 pins, 310 pinned coordinates, zero reported OSV matches (not proof of no vulnerabilities). LAB APK 184096 bytes, ROAD 27108 bytes unchanged. Artifacts reported uploaded: foundation 15697239147, coverage 15698710093, review 15698390300; not independently unpacked in this checkpoint. Independent local JVM check of exact five source blobs: 3168 layout cases (2904 READY, 264 TOO_SMALL, zero assertion failures), 484 fit combinations, 58080 tile-boundary assertions, 1000 revision cycles, 32/33 reservation boundary. All synthetic logical geometry, no actual screen measurements. 19.03 VERIFIED_LAB_FIXTURE_ONLY, NOT_APPROVED; phase 19 LAB 2/8 (25%), linked verified implementation 146/160 (91.25%), formal 8/160 (5%), field 0/7. 19.01 remains deferred without matrix credit. Next 19.04 unknown screen/firmware and safe shared fallback; actual field verification remains deferred. No main merge, ROAD activation or release. This reconciliation changes only documentation and standalone host evidence; its CI is separate.

## Independent local host check (executed 2026-12-03)
OpenJDK 21.0.12.1; kotlinc compiled five exact source blobs and the standalone harness preserved at docs/evidence/19-03/ScreenHostCheck.kt. Local `git hash-object` values matched the GitHub file results: AdaptiveViewport.kt 233b81de6f240f9c9cb6a85b90d6a86a789aa270; CarInterface.kt a15e4a7399fe1c679bc3f33b567ad8f5ba364dc7; LandscapeLayout.kt 4e3ad0307d15ff0de79eded3bc7ce0ddc2342525; PortraitLayoutOwner.kt 4bb8ca704b68ff06ba425e28af60ed6f8f7beafe; VisualIdentity.kt bcc8dd782ad07ee6c42e3fe6117f11866e93a3fd. Run from repository root:

```sh
car=android/app/src/lab/java/com/drivelink/foundation/car
kotlinc "$car/AdaptiveViewport.kt" "$car/CarInterface.kt" "$car/LandscapeLayout.kt" "$car/PortraitLayoutOwner.kt" android/app/src/main/java/com/drivelink/foundation/design/VisualIdentity.kt docs/evidence/19-03/ScreenHostCheck.kt -include-runtime -d /tmp/drivelink-screen-check.jar
java -jar /tmp/drivelink-screen-check.jar
```
Observed output:
```
PASS layouts=3168 ready=2904 too_small=264 fit=484 tile_boundary_assertions=58080 revision_cycles=1000 reservation_limit=32/33
```
Host check exits successfully. The 264 TOO_SMALL cases are expected safe rejection rather than unsupported physical screen measurements. No Android runtime, real touch dispatch, display receiver, vehicle or performance benchmark executed. No physical compatibility claim.
