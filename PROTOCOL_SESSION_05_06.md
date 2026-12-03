# 05.06 — Offline channel and session lifecycle acceptance (not production implementation)
Date: 2026-12-01.

## Verified baseline
PR #40 at bb6e218eac890e9e71737f14583a8eb05449691f: session #78 (46722325946) 97/97 including ten capability tests; audit #518 (46722325988) and consolidated #161 (46722325985) passed; 568 distinct host/probe checks. Approved original plan remains 8/160.

## Scope
Existing single-threaded DLS1 Session and Decoder fixture only. Generation identifies a connection within one Session instance, not a global identity, channel identifier or authentication token. The fixture has no USB endpoints, multiplexed channels, scheduler, threads, real reconnect, application state recovery, or transport resources. Explicit attach creates a fresh decoder and requires fresh negotiation. Terminal events retire the decoder, clear geometry, deadline and retained input.

## Acceptance suite
Ten test methods in feasibility/session-model/test_session_lifecycle_contract.py:
- 25 live-state/terminal-event combinations.
- Invalid generation values cannot mutate session or clock.
- Late terminal callbacks preserve first reason and time.
- Replacement at each live state discards partial data and isolates generations.
- Two independent session instances with interleaved events; caller must route to correct instance.
- Only a complete heartbeat renews active deadline.
- Partial active stream EOF clears geometry.
- Clock rejection is atomic; largest accepted timestamp bounds deadline.
- Generation exhaustion prevents wrap or mutation using controlled fixture state.
- 1,000 replacement cycles: weak-reference checks confirm retired unreferenced Python decoder objects are collectible after explicit GC.

Expected 107 session methods and 578 distinct host/probe checks if CI passes. Subcases are not counted as individual test methods. Weak references are not proof of native/USB resource cleanup, heap bounds, leak freedom, throughput or thread safety.

## Production gates
Verified receiver channel IDs/directions, framing, endpoint ownership and lifecycle, bounded queues and backpressure, cancellation and concurrent callback isolation, acknowledged writes, disconnect cleanup, fresh negotiation and actual measured recovery. No claim of real channel management or resumed application state. No runtime changes, merge, or formal advancement; physical gates NOT RUN.

## 19.05 contract amendment — 2026-12-03 (candidate)
The original atomic-clock statement above is superseded for current terminal loss events only. Ordinary tick/receive/attach and positive authorization continue to reject invalid timing atomically. Current detach, EOF, explicit revocation or negative authorization instead retire the decoder, clear geometry/deadline, retain the last valid clock, and block on invalid time. This is a deliberate conservative LAB policy change, not an Android or CarLife behavior claim. Foreign and already-terminal events remain inert; valid timeout precedence remains. The previous regression suite failed on its old expectation; replacement assertions explicitly require cleanup and immutable terminal state, while keeping ordinary rejection assertions. No disabled tests or relaxed positive authorization checks. See USB_PROTOCOL_FAULTS_19_05.md.
