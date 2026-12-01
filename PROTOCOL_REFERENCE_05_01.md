# 05.01 — Protocol message reference inventory (provisional, documentation only)

Date: 2026-12-01. Source: hp8crn9vmd-code/carlife@f9522db31a5244b89a2f3f555b2e0ad882b48674. Receiver-side historical source, not a manufacturer-certified spec for Honda e:NS1 2023. Nineteen source files reviewed at three pinned repository snapshots (14 original plus five cross-reference files). No upstream code imported; no generated proto classes, packet generator, Android adapter, transport, authorization implementation or physical test. Phase 02 gates remain NOT RUN. Source observation is not interoperability evidence.

## Evidence classification
- SOURCE: directly observed in pinned reference. Not a DRIVELINK supported feature.
- PARTIAL: declaration or behavior observed, mapping/semantics incomplete.
- UNKNOWN: no sufficient evidence; do not assume or transmit.
- DEVICE_VERIFIED: reserved for authorized stationary hardware evidence; zero entries.

## Channel inventory
| ID (reference) | Role | Status |
|---|---|---|
| 1 | Command/control messages | SOURCE E01,E02 |
| 2 | Video | SOURCE E01,E02,E13 |
| 3 | Media audio | SOURCE E01,E02 |
| 4 | TTS audio | SOURCE E01,E02 |
| 5 | VR audio | SOURCE E01,E02 |
| 6 | Touch/control | SOURCE E01,E02,E14 |

## Framing observations
Outer AOA wrapper: 8 bytes, channel identifier (first 4), following message length (next 4), big-endian in reference (E02,E03). Inner command header: 8 bytes, 2-byte length, 2-byte reserved, 4-byte service type (E01,E04). Video header size 12 bytes (E01); full media header semantics not established. Reference's 64 MiB AOA ceiling is not a recommended production limit. Legacy code parses command length as signed short while serialization truncates to two bytes; do not infer unsigned length semantics or copy truncation. E05 checks total read length but may repeatedly wait on zero-byte reads in its multi-chunk path. Design later tests for fragmentation, coalescing, overflow, bounded allocation, cancellation, exact write acknowledgements and deadline enforcement. DLS1 fixtures remain invented and must never be sent to hardware.

## Message catalog
Direction HU = head unit; MD = mobile device. Direction/ID here is the historical reference label, not a negotiated permission.
| Message | Reference service ID | Payload evidence | Status |
|---|---|---|---|
| HU protocol version | 0x00018001 | majorVersion #1, minorVersion #2; required int32 | SOURCE E01,E06,E09 |
| Protocol version match | 0x00010002 | matchStatus #1; required int32; reference constants match=1, not-match=2 | SOURCE E01,E07,E09 |
| Video encoder init | 0x00018007 | width/height/frameRate schema cross-referenced to request | SOURCE E01,E08,E12,E17,E19 |
| Video encoder init done | 0x00010008 | payload association pending | PARTIAL E01,E12 |
| Video encoder start | 0x00018009 | declaration only; payload semantics pending | PARTIAL E01,E12 |
| Video encoder pause | 0x0001800A | declaration only | PARTIAL E01,E12 |
| Video encoder reset | 0x0001800B | declaration only | PARTIAL E01,E12 |
| Frame-rate change | 0x0001800C | declaration only | PARTIAL E01,E12 |
| Frame-rate change done | 0x0001000D | declaration only | PARTIAL E01,E12 |

The reference uses version 1.0. This is not evidence Honda accepts it. The video encoder schema contains three required int32 fields: width #1, height #2, frameRate #3. The request mapping is cross-referenced below; exact units/ranges and response binding require further trace. A video heartbeat exists separately (E10,E13); no timing, liveness or authorization guarantee inferred. Authorization and feature configuration are separate interface families (E12); no credential format, handshake bypass, fake success or unverified features. Touch callback E14 is not proof of touch packet layout. Audio formats, OEM interruption, full-screen grants, app routes, negotiated limits and modern variants remain UNKNOWN.

## Evidence register
- E01: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/CommonParams.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/CommonParams.java) — blob `409b9cd1866062909d065652833902577328c0a5`, lines 68–105, 450–455: Header sizes, version and status constants, service and channel identifiers.
- E02: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAConnectManager.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAConnectManager.java) — blob `7b2f8602a80e14bf0395ec575c7d59c4f984dd08`, lines 40–45, 266–314, 352–363: 8-byte outer envelope, channel dispatch and length checks.
- E03: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/util/ByteConvert.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/util/ByteConvert.java) — blob `3f17dafc99817624854d30f95d2b35cc8111f470`, lines 88–127, 208–218: Big-endian integer and signed short conversions.
- E04: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/CarlifeCmdMessage.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/CarlifeCmdMessage.java) — blob `650a77a5099cad1c26bf62e7b11bfbf71319371c`, lines 47–96: 8-byte inner command header; length and reserved decoded as signed short.
- E05: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAHostSetup.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAHostSetup.java) — blob `a4f06a5ffb59f183b5225893894307726993a973`, lines 316–363: Exact-length check and repeated zero-length read risk.
- E06: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionProto.proto) — blob `90f591fb98707d8b256d1a41266b1664381bc214`, lines 1–6: Required int32 majorVersion #1 and minorVersion #2.
- E07: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionMatchStatusProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionMatchStatusProto.proto) — blob `cb613ae43f6e242c172a3476c31ff69975acb1f7`, lines 1–5: Required int32 matchStatus #1.
- E08: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeVideoEncoderInfoProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeVideoEncoderInfoProto.proto) — blob `74bb6dd0129d97252388fd9ce3a660811b0574d5`, lines 1–7: Required int32 width #1, height #2, frameRate #3; request binding corroborated by E17/E19, response remains partial.
- E09: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/logic/CarlifeProtocolVersionInfoManager.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/logic/CarlifeProtocolVersionInfoManager.java) — blob `69ad20c54a5f68d08a132fdee028f0317c7109dd`, lines 51–87: HU version sent, MD version/status stored separately.
- E10: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/ConnectHeartBeat.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/ConnectHeartBeat.java) — blob `d5653d24c752679ac7361b5ef25da0389760730d`, lines 44–76: Video-channel heartbeat observed; not authorization.
- E11: [CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h) — blob `cd4db920c6465100e791e900be9e05960956deaf`, lines includes: Six channel module families.
- E12: [CarLife-Vehicle-Lib/LibSource/include/CCmdChannelModule.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCmdChannelModule.h) — blob `c7e59de61ea54439b4126d3b6ff4c8817b149875`, lines public declarations: Separate version, encoder, authorization and feature-control interfaces.
- E13: [CarLife-Vehicle-Lib/LibSource/modules/CVideoChannelModule.cpp](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/modules/CVideoChannelModule.cpp) — blob `9bfd8ae187c0182d2a500ad7af27a8af1d72fbc8`, lines receive methods: Video header/data and heartbeat handling separated.
- E14: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/touch/CarlifeOnTouchListener.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/touch/CarlifeOnTouchListener.java) — blob `697a54e01bc30ca2d09498bbc1f66cf66fa22535`, lines 23–28: Touch callback interface; no coordinate wire schema proof.

## Gate and next work
Reference-only scope; no production implementation, code reuse or vehicle transmission. Apache-2.0 candidate at repository level; file-specific provenance/reuse review still required. No assumption that other source forks corroborate this independently. Next offline work: cross-reference message-to-schema mappings and inspect other pinned sources without copying code. 05.02 encoding work requires agreed scope and evidence; do not advance formal phase or award task credit. Approved progress 8/160; no merge.

## Cross-reference review — 2026-12-01
All nine catalog IDs agree between the historical CarLife Java and C++ definitions (E01/E16). Five IDs also agree in CarProjection (E18). The latter parses the INIT request as VideoEncoderInfo; HeadSwap independently reads fields 1, 2 and 3 as width, height and frame rate (E17/E19). This corroborates a source-level binding, not Honda support. INIT_DONE remains PARTIAL: CarProjection constructs a response builder but sends the original incoming payload; HeadSwap calls a response builder with selected values. Neither is proof of applied/measured output. HeadSwap reads field 1 in FRAME_RATE_CHANGE, calls a response builder, and has distinct START/PAUSE/RESET dispatch; exact response schema remains unreviewed. Reject unconditional match, fabricated device identity, unsolicited startup and Android Auto-dependent behavior from reference implementations. No code copied. CarProjection no confirmed reuse license, HeadSwap GPL hold. No independent field observations or compatibility assumptions. Missing C++ packet processor implementation path returned 404; not used as evidence.

- E15: [CarLife-Vehicle-Lib/LibSource/modules/CCmdChannelModule.cpp](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/modules/CCmdChannelModule.cpp) — blob `9ad0d0f148de5875a7411138598fda3019a9fd84`, 51–73, 106–123: Wrapper delegates encoder and version operations to packet processor.
- E16: [CarLife-Vehicle-Lib/LibSource/include/CTranRecvPackageProcess.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CTranRecvPackageProcess.h) — blob `a932a373fb390ba05404aefbb600fb46bbfd796d`, 65–79, 272–295: C++ receiver-side constants agree with nine Java reference service IDs.
- E17: [app/src/main/java/com/projection/car/MsgProcess.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/MsgProcess.java) — blob `bb63ddaa62f6eb8e68062af717f9b3acc777c7ec`, 466–521: INIT decodes VideoEncoderInfo; INIT_DONE echoes incoming payload despite constructing a builder. Unconditional version match and hardcoded device identity are excluded from DRIVELINK.
- E18: [app/src/main/java/com/projection/car/Utils.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/Utils.java) — blob `67e7384a492f2f86c019e2fc4c88f1f3ddb94036`, 20–43, exportCMDMsg/exportVideoMsg: Matching five catalog IDs; 8-byte command and 12-byte video headers. No reuse license confirmed.
- E19: [android/app/src/main/java/com/yegorkapomidorka/headswap/CarLifeSession.kt](https://github.com/hp8crn9vmd-code/headswap/blob/9d7d052b06b9e431ce1571e42f06eed01367897d/android/app/src/main/java/com/yegorkapomidorka/headswap/CarLifeSession.kt) — blob `336043062d64d3b6dd80c3e571766791a245cd94`, 515–541, 627–657: INIT reads fields 1/2/3; INIT_DONE sends chosen values via builder; frame-rate change reads field 1; pause/reset are distinct. AA-dependent implementation excluded.

## Verification record
Original 6124f2a: Source audit 46712530989 and consolidated 46712530581 passed; 514 host/probe checks, but no protocol catalog-specific test in that revision. Added catalog schema/evidence checks, pinned tree verification and negative tests in this revision. These verify documentation consistency and file identity, not message semantics or device behavior. CI pending.

## Final catalog consistency review
Revision de2c4ca passed source audit #499 (46713393691) with 101 tests, including eight catalog tests, and consolidated #151 (46713393617) with 522 distinct host/probe checks. Remote verification matched 19/19 source blobs (CarLife 16, CarProjection 2, HeadSwap 1). Final review found the validator could accept changed field names, wrong evidence links or promotion of a partial entry when fields were structurally valid. Fix: exact reviewed message names and field contracts, minimum evidence links, 19-record coverage, strict channel ID types and primary pin, rename stale unbound_schema key. Six new negative tests. No new source claims. Final revision CI pending.

Scope decision: this is a bounded nine-message initial catalog, not full CarLife coverage. Six entries remain partial, all six channels and all nine IDs are historical source observations, zero device-verified. Audio, touch, authorization, feature capabilities, media limits and current receiver semantics remain open; do not infer from field names. 05.01 documentation can be recorded as provisionally verified for this subset after CI; full original-plan task acceptance is blocked. Next offline preparation may specify synthetic encoding acceptance cases without a runtime implementation. No merge or physical progress credit.
