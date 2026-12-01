# 05.02 — Offline encoding acceptance preparation (not production implementation)
Date: 2026-12-01.
Baseline: 3273a344bcdf9abc2a21d1e2c1cd65f013821ff0. 05.01 reference subset passed source audit #501 (46714186787), consolidated #153 (46714186877), 107 audit tests (14 catalog), 528 distinct host/probe checks including 60 Java assertions, 19/19 evidence identities. Nine historical service identifiers, three source-backed payload schemas, six partial. Full CarLife catalog and device compatibility remain unverified.

## Scope decision
Reuse only the existing original DLS1 synthetic host fixture in feasibility/session-model/session_model.py, blob 25230beb58ca269fe45d69454a708a66a06c94a5. No changes to the runtime encoder or decoder, no new wire format, no upstream code import, no Android adapter, no USB/network output. Never send DLS1 to hardware. This is a provisional acceptance test suite, not completion of original 05.02 production work.

## Fixture envelope
DLS1 magic (4 bytes), kind (1 byte), big-endian unsigned payload length (4 bytes), opaque payload 0..256 bytes. Total 9..265 bytes. Five synthetic kinds VERSION, CAPABILITY, READY, HEARTBEAT, STOP. The existing frame() validates kind and byte payload size only; session semantics and authorization remain independent. No fixture number, geometry, timeout, or limit is a real CarLife requirement. No peer frame can grant authorization.

## Acceptance tests
Ten test methods in test_encoding_contract.py: version golden bytes, capability golden bytes, three empty-message golden vectors, exact 256-byte boundary, over-limit rejection, invalid kind rejection, nonbytes rejection, deterministic output and opaque payload preservation across 1000 repeats, authorization cannot be granted by framing, structurally valid but semantically invalid version rejection. Expected bytes are literals independent of frame(); no round-trip-only oracle. Existing 57 session tests remain unchanged; consolidated workflow already discovers test_*.py. Expected 67 session tests and 538 distinct host/probe checks if all pass; CI pending.

## Future production requirements (blocked)
Real encoder work must wait for an authorized handshake and verified receiver-specific protocol/limits. Require explicit schema/direction/capability binding, checked length arithmetic, bounded allocation, no truncation, deterministic serialization of valid data, explicit unsupported-field behavior, session and consent gates, actual write acknowledgement and backpressure, and independent interoperability vectors. No placeholder success, fabricated identity, unsupported response, unsafe media or permission bypass. No physical acceptance or phase advancement; original approved progress 8/160.
