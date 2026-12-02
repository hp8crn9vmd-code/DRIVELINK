# 10.08 — Honda e:NS1 physical display verification readiness
Date: 2026-12-02. Status: PREPARED / NOT RUN. This document supplements, never replaces, FIELD_TEST_PROTOCOL.md. Original acceptance is maximum verified display area without disabling OEM functions. No hardware access or real adapter established; do not award task credit.

## Baseline
PR #91 revision 2001829d58b632938ba372a4963534bbc86147ce, 1025 checks verified. Diagnostic artifact [15604541179](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46883398856/artifacts/15604541179), expires 2026-12-16T12:40:31Z. ZIP digest SHA256 5843484f4cf3ecf1e1b70a60c88e0d09c6a6fc326865c6fae9335b9c10b2c1b0. Download through authenticated GitHub access, extract, compare APK against included SHA256SUMS.txt and verify signature before installation; do not confuse ZIP digest and APK digest. Independent archive/APK bytes not inspected here. Debug build, descriptor probe only, not projection app.

## Execution order
| Field gate | Readiness | Evidence |
|---|---|---|
| D02-01 | Ready when Android API29+ phone, stationary Honda, verified probe and operator available | USB-01–06 and applicable LC-01–08 from FIELD_TEST_PROTOCOL.md and probe README; no byte I/O |
| D02-02 | Blocked until D02-01 review | Independent actual Android launch/runtime; AA/debugging off |
| D02-03 | Blocked until D02-02 and reviewed real adapter | Authorized CarLife handshake/version/capability/grant evidence |
| D02-04 | Blocked until D02-03 and real display/input adapter | Physical vs declared canvas, exact permitted/reserved rectangles, rendered bounds, rotation, boundary touch |
| D02-05 | Blocked until D02-04 | Supported mode grant, shared fallback, denial/timeout, optional expansion only if explicitly supported |
| D02-06 | Blocked until D02-05 and real media/input adapter | OEM preemption, immediate output/touch revocation, nested interruption if supported, fresh grant and readiness, detach, resume latency |
| D02-07 | Blocked until D02-06 and actual app adapters | Reviewed five-app and parked-only video acceptance |

Park safely, parking brake applied. No test while driving; stop immediately on unexpected OEM behavior, heat, blocked open, permission failure or ambiguity. No firmware changes, guessed commands, identity spoofing, DLS1 traffic, forced full-screen, or unsupported touch injection. Follow original USB probe directions; do not deliberately induce a blocked USB call. No later gate may be executed solely because a host model passed.

## 10.08 later measurement matrix (not executable yet)
- Record physical panel dimensions only from measured or identified authoritative evidence; do not infer pixel dimensions from 15.1-inch diagonal. Separate encoder resolution, receiver canvas, actual allocated viewport, reservations and observed rendered bounds. Record coordinate frame and units.
- For each supported mode/orientation, verify rendered content is contained in current permitted rectangle and avoids reserved zones; compare test markers to observed positions with recorded method/uncertainty. Record actual touched and expected coordinates, no unsafe UI interaction. Unknown geometry blocks acceptance.
- Expansion: attempt only documented/supported OEM mechanism after reviewed adapter and explicit permission. If denied/unsupported, retain verified shared viewport; do not describe fallback as successful full-screen expansion.
- OEM overlay: use only supported vehicle UI controls, stationary. Observe interruption, no projection/input while OEM owns display, release, fresh grant and new evidence; do not infer success from synthetic tests. Record elapsed times only with valid measurement method.
- Reconnect: confirm old grant and input ticket invalid, new current authorization and geometry after safe reconnect. Stop on malfunction. Never claim actual app state resume from in-memory checkpoint alone.
- Optional metrics: stable FPS, dropped frames, A/V sync, p50/p95 latency, CPU/RAM, thermal and power; use documented methods and sample counts; otherwise NOT MEASURED. No invented acceptance thresholds.

## Decision
D02-01 is the only next executable field gate when hardware prerequisites are met. 10.08 remains blocked until actual verified display evidence, 10.06 expansion remains blocked until supported extension evidence. 10.07 LAB tests passed, physical support unknown. Formal 8/160 unchanged. Use template HONDA_FIELD_EVIDENCE_TEMPLATE.md; do not upload private raw evidence to public GitHub.
