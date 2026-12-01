# 06.03 — Protocol information analysis (offline LAB)
Date: 2026-12-01.

## Verified baseline
06.02 at b74ea13cfc3df1d0eba5f90e37da4bf707056c39: session #93 (46726342648), source audit #552 (46726342576), consolidated #176 (46726342786) all passed. 147 session-suite methods and 618 distinct host/probe checks. Approved original plan remains 8/160.

## Scope
The historical protocol catalog and 05.05 acceptance distinguish a declared DLS1 video tuple from hardware capability. DLS1 is exclusively a synthetic fixture. This module consumes the existing Session object synchronously; it does not decode a live CarLife message or read an Android receiver. No changes to the existing session or USB runtime.

## Contract
- Missing or mismatched generation is UNKNOWN; pending negotiation is PENDING; only READY/ACTIVE with valid geometry exposes DECLARED video. Closed/blocked sessions expose no current declaration or version. Inconsistent geometry/state fails closed.
- Accepted version 1.0 reflects the synthetic state machine's fixed version, not a real receiver negotiation or authenticated grant.
- Validate the existing width/height 1..4096 and fps 1..60 fixture limits with strict integer types. No claim these are real receiver limits.
- Physical screen size, permitted viewport, measured FPS, audio capabilities, touch capabilities and screen identity remain unavailable. Reported frame dimensions are not panel dimensions.
- Analysis is read-only and does not advance the clock. The owner must process lifecycle events and refresh snapshots before any later use. No runtime readiness or authorization token.
- Combine independent USB analysis and protocol evidence into one report, without inferring a shared physical endpoint from matching local generation numbers. Only the existing unique accessory candidate can contribute endpoint identity. The DLS1 fixture never creates screen identity. No automatic profile selection.
- The model is a single-threaded LAB contract; inputs and generation ownership are controlled by the test harness. Internal consistency checks are limited to state and geometry, not authentication or protection against arbitrary in-process mutation.

## Tests and remaining gates
Ten acceptance methods cover absent and mismatched sessions, pending stages, declared versus measured values, geometry boundaries, terminal lifecycle, corrupt state, read-only snapshots, USB/identity separation, ambiguous/conflicting/stale USB and invalid arguments. Expected 157 session-suite methods and 628 distinct aggregate checks; CI pending. Physical gates D02-01 through D02-07 remain NOT RUN. Actual receiver-specific protocol evidence and adapter validation remain necessary. Full original master plan archive missing. No merge or formal advancement.
