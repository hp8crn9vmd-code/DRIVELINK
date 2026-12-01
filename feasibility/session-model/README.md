# 02.03 — Independent session feasibility: synthetic model

Status: offline preparation; actual CarLife handshake NOT EXECUTED. No Android phone available; D02-01 and D02-02 remain deferred.

## Observed pinned CarLife reference

Repository hp8crn9vmd-code/carlife at f9522db31a5244b89a2f3f555b2e0ad882b48674. Vehicle-side reference, not proof of Honda receiver behavior.

- [CarlifeProtocolVersionProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionProto.proto) blob 90f591fb98707d8b256d1a41266b1664381bc214: separate major and minor version fields.
- [CarlifeProtocolVersionMatchStatusProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeProtocolVersionMatchStatusProto.proto) blob cb613ae43f6e242c172a3476c31ff69975acb1f7: match status separate from version.
- [CarlifeVideoEncoderInfoProto.proto](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/protobuf/proto/CarlifeVideoEncoderInfoProto.proto) blob 74bb6dd0129d97252388fd9ce3a660811b0574d5: width, height and frame rate fields.
- [CarlifeProtocolVersionInfoManager.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/logic/CarlifeProtocolVersionInfoManager.java) blob 69ad20c54a5f68d08a132fdee028f0317c7109dd: receiver-side version message and match status storage.
- [ConnectHeartBeat.java](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Android-Vehicle/src/com/baidu/carlifevehicle/connect/ConnectHeartBeat.java) blob d5653d24c752679ac7361b5ef25da0389760730d: separate heartbeat behavior; timing is reference-specific.
- [CCmdChannelModule.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCmdChannelModule.h) blob c7e59de61ea54439b4126d3b6ff4c8817b149875: version, encoder control and authorization callbacks are separate operations. No authentication implementation imported or emulated.

## Synthetic experiment (original, host-only)
The DLS1 fixture envelope, message numbers, payloads, version 1.0, limits and 1000 ms deadline are invented solely for tests. They are NOT CarLife packet format, IDs, accepted version, limits, timeouts or negotiated capabilities. The model is not a CarLife implementation; no source code from references copied. No network listener, USB connection, production Android dependency, credential handling or vehicle I/O. Authorization outcome is an externally injected test oracle, never derived from peer messages; absent or denied authorization blocks the model. No authorization shortcut may be moved into a real transport.

The single-thread model exercises fragmented/coalesced byte handling, bounded length and chunk input, terminal errors, version order, explicit authorization prerequisite, capability validation, ready/active transitions, heartbeat expiration, clean/partial EOF, stale generation rejection and disconnect. Bounds are fixture values, not hardware specs. Real concurrency, authentication, USB framing, supported handshake and interoperability remain unresolved. No performance or screen claim. Run: python3 -m unittest discover -s feasibility/session-model -p 'test_*.py' -v

## D02-03 deferred gate
After D02-01 and D02-02 hardware prerequisites, use documented authorized receiver interface, actual receiver identity/firmware, permission and supported negotiation; capture redacted evidence of successful version/capability exchange and valid authorized session. If authentication/authorization is required and cannot be satisfied legitimately, stop. Do not send synthetic DLS1 bytes to any real device. No progress credit until physical acceptance. Full phase 02 remains blocked.

## Offline verification record — 2026-12-01
- PR #11 synchronized with 02.02 via b22f69808f8f263a1df07d8a5203c6289d8c9d42.
- Terminal state/reason preserved; invalid and stale generations ignored; partial preauthorization input blocks authorization.
- Decoder compacts once per chunk, retires on EOF/termination, discards partial data, and is replaced on attach.
- Verified head 023973ed8884823ae5d38209ae5419cc06b225a6, synthetic merge b389aaf: session run #17 (46664625149) passed 51 tests; source audit #249 (46664625315) succeeded. Includes 500 reconnect cycles, 5000 seeded valid frames, 1000 malformed headers, 264 truncated frames, 25 state/message combinations and 15 deadline cases.
- CI follow-up 9fed5ba009a3bc0925b35c4491ffa9e19280bf73 pins Ubuntu 24.04 runner family and checkout Node24 commit, logs Python version and treats Python warnings as errors. Exact runner image and Python patch version are not pinned. Follow-up run pending verification at time of writing.
- No performance benchmark, concurrency proof, actual USB session or CarLife compatibility established. D02-03 remains deferred; approved progress 8/160 (5%). Do not merge or mark physical gate passed.
