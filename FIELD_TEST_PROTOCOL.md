# Phase 02 field verification protocol
Status: PREPARATION ONLY — all seven gates NOT RUN. No acceptance or merge. Execute sequentially after reviewer authorization. Park safely, parking brake applied; stop on OEM malfunction, unexpected output, heat, or blocked descriptor. Never modify vehicle firmware, spoof identity, bypass permissions, send synthetic DLS1 bytes, or test video while moving. Use supported OEM UI only.

## Common evidence
Record date/time and timezone, test ID, operator, phone model/Android API, vehicle model/year/visible firmware, port and cable, exact commit and APK SHA256, debug signing status, expected/observed outcome, sanitized report, exceptions and reviewer. Do not record serials, contacts, credentials, private identifiers or personal destinations. Status NOT RUN / BLOCKED / FAIL / PASS (reviewed only). Missing evidence is BLOCKED, never PASS.

## D02-01 — descriptor probe (first executable gate)
Prerequisite: Android API29+, stationary Honda e:NS1, known data cable, supported projection port, verified diagnostic APK from successful artifact. No Android Auto, ADB or wireless debugging required.
| ID | Action | Expected evidence |
|---|---|---|
| USB-01 | Install on phone, launch manually, scan unplugged | installation and baseline no accessory |
| USB-02 | Connect cable, select supported OEM CarLife mode if needed, scan | intended accessory uniquely enumerated |
| USB-03 | Request permission, deny | no descriptor open |
| USB-04 | Request again, grant intended accessory, rescan | current permission confirmed |
| USB-05 | Open-close once | acquired and closed descriptor, no byte I/O |
| USB-06 | Unplug and rescan, reconnect and repeat once if safe | detach and fresh permission check; OEM normal |
| LC-01–08 | Follow lifecycle table in feasibility/usb-probe/README.md | timeout, detach, denial, recreation, stalled open, destruction, reconnect observations |
If no unique accessory, permission missing, or blocked open, stop; no repeated forced opens. LC-05 is conditional on observed delay, not a requirement to deliberately hang the vehicle. Record unexercised cases separately. Descriptor success does not establish protocol compatibility.

## Later gates — blocked until prerequisites and real adapters exist
| Gate | Prerequisite | Evidence required |
|---|---|---|
| D02-02 | Reviewed D02-01 | Actual installation/launch and independent runtime; document AA/debugging off; no claim beyond tested operations |
| D02-03 | D02-02 and reviewed authorized real protocol adapter | Supported handshake, version, capability exchange, denial and reconnect; no synthetic fixture traffic |
| D02-04 | D02-03 and real display/input adapter | Receiver-reported canvas, permitted/reserved areas, actual rendered geometry, rotation, boundary touch mapping |
| D02-05 | D02-04 | Explicit supported mode grant, shared fallback, denied/timeout handling, OEM preemption and resume; never override reserved area |
| D02-06 | D02-05 and real media/input integration | OEM priority, immediate output/input revocation, nested interruptions, fresh resume, disconnect, measured latency |
| D02-07 | D02-06 and real Android app adapters | Phone dial confirmation, WhatsApp user-mediated share, Maps supported intent, Assistant supported route, YouTube only verified parked; consent, capture restrictions, continuous revocation and LAB exclusion evidence |
No later gate is executable merely because a host model exists. Use app-specific public API and consent; no arbitrary touch injection. Do not drive for motion testing; use reviewed safe bench/simulation and mark it as such. Record real measurements separately from synthetic results.

## Review and stop rules
Reviewer checks evidence and dependencies before PASS; failures require root-cause analysis and retest. Do not advance on BLOCKED/FAIL/NOT RUN. Keep approved progress 8/160 until acceptance. Refer to DEFERRED_TESTS.md and PHASE_02_FEASIBILITY_REPORT.md.

## Diagnostic baseline and lifecycle review (2026-12-01)
Verified source c650f4eeb48b0e1d020820147a45cdefdca3a187, consolidated run 46686927096 (#110), standalone run 46686927906 (#129): eight successful workflows, 451 distinct host checks (391 Python, 60 Java), double build and static gate PASS. Consolidated artifact 15511105687 expires 2026-12-15 16:05:53 UTC. Archive SHA256 0817e420585566521d3177ec80dda8bf224174bb1833d993b8e44d997b2c7d83 is ZIP digest, not APK digest; check extracted SHA256SUMS.txt. Independent artifact bytes not inspected. Debug signing only; separate CI runs may use different keys.
Source review: single process worker, application-context USB manager, weak Activity reference, completion publication on main thread before lease release, bounded history. No measured heap/CPU/latency; system USB calls can block, descriptor timeout is diagnostic only. No forced retries. Main-thread enumeration and permission checks may also stall; record observed responsiveness. Equality of accessory descriptors is not proof of a unique physical device across reconnect. No protocol traffic is authorized.
For LC recreation cases, verify same process history retained and completion visible before next open; verify no second open while lease busy. For observed stalls only, record timeout and stop, do not induce a hang. After process death history is lost; copy sanitized report before closing where possible. On disconnect verify no open until fresh enumeration and current permission; do not claim automatic reconnect. Record memory/latency only if measured with a reviewed method, otherwise NOT MEASURED. All actual lifecycle outcomes remain NOT RUN. End offline hardening iteration; D02-01 field evidence is the next mandatory acceptance dependency. No merge or production progression.
