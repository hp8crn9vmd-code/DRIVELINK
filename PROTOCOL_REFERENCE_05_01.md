# 05.01 — Protocol message reference inventory (provisional, documentation only)

Date: 2026-12-01. Source: hp8crn9vmd-code/carlife@f9522db31a5244b89a2f3f555b2e0ad882b48674. Receiver-side historical source, not a manufacturer-certified spec for Honda e:NS1 2023. Fourteen source files reviewed at pinned paths. No upstream code imported; no generated proto classes, packet generator, Android adapter, transport, authorization implementation or physical test. Phase 02 gates remain NOT RUN. Source observation is not interoperability evidence.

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
| Video encoder init | 0x00018007 | width/height/frameRate schema exists; exact association pending | PARTIAL E01,E08,E12 |
| Video encoder init done | 0x00010008 | payload association pending | PARTIAL E01,E12 |
| Video encoder start | 0x00018009 | declaration only; payload semantics pending | PARTIAL E01,E12 |
| Video encoder pause | 0x0001800A | declaration only | PARTIAL E01,E12 |
| Video encoder reset | 0x0001800B | declaration only | PARTIAL E01,E12 |
| Frame-rate change | 0x0001800C | declaration only | PARTIAL E01,E12 |
| Frame-rate change done | 0x0001000D | declaration only | PARTIAL E01,E12 |

The reference uses version 1.0. This is not evidence Honda accepts it. The video encoder schema contains three required int32 fields: width #1, height #2, frameRate #3. Exact units/ranges and message binding require further trace. A video heartbeat exists separately (E10,E13); no timing, liveness or authorization guarantee inferred. Authorization and feature configuration are separate interface families (E12); no credential format, handshake bypass, fake success or unverified features. Touch callback E14 is not proof of touch packet layout. Audio formats, OEM interruption, full-screen grants, app routes, negotiated limits and modern variants remain UNKNOWN.

## Evidence register
- E01: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/CommonParams.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/CommonParams.java) — blob `409b9cd1866062909d065652833902577328c0a5`, lines 68–105, 450–455: Header sizes, version and status constants, service and channel identifiers.
- E02: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAConnectManager.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAConnectManager.java) — blob `7b2f8602a80e14bf0395ec575c7d59c4f984dd08`, lines 40–45, 266–314, 352–363: 8-byte outer envelope, channel dispatch and length checks.
- E03: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/util/ByteConvert.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/util/ByteConvert.java) — blob `3f17dafc99817624854d30f95d2b35cc8111f470`, lines 88–127, 208–218: Big-endian integer and signed short conversions.
- E04: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/CarlifeCmdMessage.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/CarlifeCmdMessage.java) — blob `650a77a5099cad1c26bf62e7b11bfbf71319371c`, lines 47–96: 8-byte inner command header; length and reserved decoded as signed short.
- E05: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAHostSetup.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/AOAHostSetup.java) — blob `a4f06a5ffb59f183b5225893894307726993a973`, lines 316–363: Exact-length check and repeated zero-length read risk.
- E06: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionProto.proto) — blob `90f591fb98707d8b256d1a41266b1664381bc214`, lines 1–6: Required int32 majorVersion #1 and minorVersion #2.
- E07: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionMatchStatusProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionMatchStatusProto.proto) — blob `cb613ae43f6e242c172a3476c31ff69975acb1f7`, lines 1–5: Required int32 matchStatus #1.
- E08: [CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeVideoEncoderInfoProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeVideoEncoderInfoProto.proto) — blob `74bb6dd0129d97252388fd9ce3a660811b0574d5`, lines 1–7: Required int32 width #1, height #2, frameRate #3; exact binding to service ID not established.
- E09: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/logic/CarlifeProtocolVersionInfoManager.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/logic/CarlifeProtocolVersionInfoManager.java) — blob `69ad20c54a5f68d08a132fdee028f0317c7109dd`, lines 51–87: HU version sent, MD version/status stored separately.
- E10: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/ConnectHeartBeat.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/ConnectHeartBeat.java) — blob `d5653d24c752679ac7361b5ef25da0389760730d`, lines 44–76: Video-channel heartbeat observed; not authorization.
- E11: [CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h) — blob `cd4db920c6465100e791e900be9e05960956deaf`, lines includes: Six channel module families.
- E12: [CarLife-Vehicle-Lib/LibSource/include/CCmdChannelModule.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCmdChannelModule.h) — blob `c7e59de61ea54439b4126d3b6ff4c8817b149875`, lines public declarations: Separate version, encoder, authorization and feature-control interfaces.
- E13: [CarLife-Vehicle-Lib/LibSource/modules/CVideoChannelModule.cpp](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/modules/CVideoChannelModule.cpp) — blob `9bfd8ae187c0182d2a500ad7af27a8af1d72fbc8`, lines receive methods: Video header/data and heartbeat handling separated.
- E14: [CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/touch/CarlifeOnTouchListener.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/touch/CarlifeOnTouchListener.java) — blob `697a54e01bc30ca2d09498bbc1f66cf66fa22535`, lines 23–28: Touch callback interface; no coordinate wire schema proof.

## Gate and next work
Reference-only scope; no production implementation, code reuse or vehicle transmission. Apache-2.0 candidate at repository level; file-specific provenance/reuse review still required. No assumption that other source forks corroborate this independently. Next offline work: cross-reference message-to-schema mappings and inspect other pinned sources without copying code. 05.02 encoding work requires agreed scope and evidence; do not advance formal phase or award task credit. Approved progress 8/160; no merge.
