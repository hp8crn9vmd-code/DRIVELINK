# Phase 01 — consolidated source diagnostic report (01.08)

Date: 2026-11-30. Baseline: bea50de22718946e7c40987fae0ed22dccf9b419. Governing plan V3.0; target V1.0. This closes the static-audit scope only if CI and owner acceptance succeed. It does NOT establish feasibility or approve implementation, code imports, APK releases or vehicle compatibility.

## Evidence summary
- 13 repositories + 2 release source snapshots; six fork relationships; three fork/parent pins identical, not independent implementations.
- 15 license decisions: eight GPL holds, four conditional permissive, three no-copy. Product license remains undecided.
- 133 pinned evidence occurrences across architecture, dependency, USB, media and settings audits; repeated paths and snapshots count separately.
- 54 planned USB/media/settings scenarios, not executed on hardware or Android. 69 unit tests verified on corrected 01.07 CI; they test audit tools, not vehicle behavior.
- 115 descriptor occurrences and 45 binary path occurrences from dependency inventory, including repeats and wrappers; no resolved SBOM.
- Full Master Plan V3.0 verbatim copy and independent APK byte hashes remain pending. Earlier unresolved source-selection text in SOURCE_AUDIT.md was superseded by its final fork/release resolution section.

## Source selection and boundaries
| Family | Strength worth investigating | Constraint / decision |
|---|---|---|
| CarLife | Receiver-side channel/protocol reference, Apache-2.0 candidate | Old receiver implementation, not phone baseline; review component rights before any import |
| CarProjection | Phone-side USB + MediaProjection + AVC, inspected path lacks AA server | No explicit reuse license, legacy SDK, accessibility/root-related paths; no copying or assumption of independent app hosting |
| HeadSwap | Accessory streams, session structure, diagnostics | AA host path excluded; GPL hold; some queues unbounded |
| Desktop/HSD | Lifecycle ownership, virtual display, route and permission states | Delegated/privileged routes not acceptable; portrait limitations, HSD upstream docs-only |
| myproject/Lite/7 | Bounded reopen, adaptive layout, manual touch checks | GPL hold, AA geometry or delegated host; source not proof of APK behavior; tablet excluded |
| CarPToCarL | Queue and media-state concepts, distinguishes stream vs canvas | Wireless CarPlay excluded; MIT candidate only with provenance review |

## Proposed independent path (not final architecture)
Authorized USB accessory -> bounded transport -> authorized CarLife protocol session -> capability evidence -> supported geometry/config -> owned surface/AVC and audio adapters -> validated touch and five-app interface. Recovery owns resources by generation; diagnostics observes state; policy gates actions. Prefer platform APIs and small original modules; no AA, Wi-Fi debugging, root, extra hardware/server, car firmware modification, protected feature bypass or OEM control interference. No guaranteed cross-app embedding or physical fullscreen. Requested/Supported/Applied/Measured must remain distinct. No performance target is represented as measured.

## Risk register
- **R01 / critical: USB-only independent CarLife session not proved on Honda.** Gate: Establish authorized accessory discovery, permission, open and supported protocol handshake with Android Auto, root, wireless debugging and extra hardware absent; stationary vehicle. Stop rule: No independent handshake: stop progression to implementation; do not bypass authorization.
- **R02 / critical: Five app functions cannot be assumed embeddable or controllable through public Android APIs.** Gate: Individually demonstrate supported Phone, WhatsApp, Maps, YouTube when parked, and Assistant interaction/routing; respect user consent, app limitations and capture policy. Stop rule: Record each unavailable function; obtain scope decision before treating product as feasible.
- **R03 / high: Honda physical panel, negotiated canvas and permitted viewport may differ.** Gate: Record receiver capability, actual encoded dimensions, visible viewport and touch bounds; preserve OEM menus and safety controls. Stop rule: Do not claim or force physical fullscreen; supported viewport only.
- **R04 / critical: Driving state or media safety capability unknown.** Gate: Verify trustworthy parked-state policy and safe handling of unknown/transition states. Stop rule: Fail closed for video and unsafe interactions; never defeat OEM safety.
- **R05 / high: Fragmentation, unsafe lengths, queue growth and write stall.** Gate: Test bounded incremental parser, malformed input, resource limits, control priority and transport backpressure. Stop rule: Reject invalid frames and release resources; no unbounded allocation.
- **R06 / high: Stale service callbacks, permission races and reconnect loops.** Gate: Generation-owned lifecycle, repeated attach/detach, deny/revoke, timeout and recovery tests. Stop rule: Bound retries, cancel obsolete owners; no silent wireless fallback.
- **R07 / high: Encoder target, actual stream and displayed result can diverge.** Gate: Intersect codec/receiver capability, capture output format and rate, measure display separately. Stop rule: Unsupported or unmeasured values explicitly shown; no fake settings.
- **R08 / high: Audio, calls, assistant and touch may require unavailable privileges.** Gate: Test public APIs, consent, capture opt-out, audio focus, input boundaries and per-app integration. Stop rule: No privileged workaround; block unavailable feature.
- **R09 / high: GPL or absent license, unreviewed binary/dependency provenance.** Gate: Per-component rights, notices, resolved graph, integrity and security review before reuse. Stop rule: No code or binary import until approved; independent implementation from lawful interface facts.
- **R10 / high: Performance and broad screen compatibility unmeasured.** Gate: Benchmark phone and stationary receiver latency, CPU/RAM/thermal, recovery, sustained operation; classify only with evidence. Stop rule: No universal support or speed multiplier claims.
- **R11 / medium: API rate limit can interrupt CI.** Gate: Use fresh job-local tree cache and verify pinned evidence; retain fail-closed remote errors. Stop rule: Do not suppress errors; investigate failed CI before approval.
- **R12 / medium: Verbatim master plan and original APK bytes not archived in repo.** Gate: Recover exact approved master plan; independently verify APK hashes/signatures if used for comparative testing. Stop rule: Do not fabricate plan contents or binary verification.

## Phase 02 entry checklist (proposed, not a replacement for Master Plan task numbering)
- F01 USB and accessory discovery: Identify compatible attachment and public permission path; no extra hardware. — NOT EXECUTED
- F02 Independent session: Authorized CarLife handshake and usable channel without AA, Wi-Fi debugging or root. — NOT EXECUTED
- F03 Screen geometry: Record advertised, encoded and visibly rendered geometry; actual Honda permitted viewport. — NOT EXECUTED
- F04 OEM coexistence and recovery: Verify supported resume from OEM UI and bounded detach/reattach without interference. — NOT EXECUTED
- F05 Media/input: Verify encoder output, touch boundaries, audio focus/capture and supported mic paths. — NOT EXECUTED
- F06 Five-app integration: Test each required app separately using supported interfaces; note unavailable features. — NOT EXECUTED
- F07 Safety: Verify stationary-only video and unknown-state denial; preserve OEM safety. — NOT EXECUTED
- F08 Evidence and go/no-go: Record dated test artifacts and device/firmware versions; decide before implementation. — NOT EXECUTED

Required hardware evidence: actual Android phone/OS and Honda e:NS1 2023 receiver/firmware, verified data cable and parked vehicle; redacted logs with timestamps and observed screen behavior. Emulators or host CI cannot prove receiver interoperability. If unavailable, Phase 02 remains pending. No safety or authorization bypass. Exact next task follows the governing plan.

## Audit traceability
- 01.01: [SOURCE_AUDIT.md](SOURCE_AUDIT.md) / [references/sources.json](references/sources.json) — pinned baseline blobs `b710307c47d2b64db6ae8440f7fa744bbc8409ac`, `af1831a05766bd7dfd8440f245e92d49853f0a3a`.
- 01.02: [LICENSE_AUDIT.md](LICENSE_AUDIT.md) / [references/licenses.json](references/licenses.json) — pinned baseline blobs `d4efe3f104a5267d31db77ae21878c50ec1a96f5`, `71d9a3c79c3747f63357b970054b83a2bf76f20f`.
- 01.03: [SOURCE_ARCHITECTURE_AUDIT.md](SOURCE_ARCHITECTURE_AUDIT.md) / [references/architecture.json](references/architecture.json) — pinned baseline blobs `e294d0908e1291521a88b3557f2cdb82ff6df77c`, `7a33b015baa2edee9f9c3004748928299737988c`.
- 01.04: [DEPENDENCY_AUDIT.md](DEPENDENCY_AUDIT.md) / [references/dependencies.json](references/dependencies.json) — pinned baseline blobs `1350ac82031ec62728d3290b5f22b30a1979d3f7`, `787356201098286c1791a2797e75169ab4973880`.
- 01.05: [USB_CONNECTION_AUDIT.md](USB_CONNECTION_AUDIT.md) / [references/usb-audit.json](references/usb-audit.json) — pinned baseline blobs `8cc1ffcd5d6f2bb3ea760dacce971ec08cd8c6d1`, `97799523694ecf6b07fc3e3c05bc21d30c2b65e8`.
- 01.06: [MEDIA_DISPLAY_AUDIT.md](MEDIA_DISPLAY_AUDIT.md) / [references/media-audit.json](references/media-audit.json) — pinned baseline blobs `90f0f352c86c9e0debcc81b25ed348a9fe988c9c`, `4546980a3b714f18004b8e20bff4abe50a876d1b`.
- 01.07: [SETTINGS_AUDIT.md](SETTINGS_AUDIT.md) / [references/settings-audit.json](references/settings-audit.json) — pinned baseline blobs `e30d6d018d99bb0ae136c50face78eca38c26fce`, `34349076c305240d342430c96d3da726c2de57ce`.

## Decision
Static-audit deliverables assembled; CI verifies the consolidation and upstream evidence metadata. Feasibility status NOT PROVEN. Critical risks remain open; no external code reuse approved. Phase 02 may investigate feasibility only after owner approval; no commitment to implementation until critical tests pass. 
