# 05.03 — Offline decoding acceptance preparation (not production implementation)
Date: 2026-12-01.

## Verified baseline
PR #37, commit 7c267bb08c45ef81b92c44db9daee89950388b8a: session #72 (46720079717) 67/67 tests including 10 encoding acceptance tests; audit #503 (46720080098) 107/107; consolidated #155 (46720079616) all jobs successful, 538 distinct host/probe checks (duplicate workflow executions excluded). Original approved progress remains 8/160.

## Scope
Only the existing synthetic offline DLS1 Decoder in feasibility/session-model/session_model.py (blob 25230beb58ca269fe45d69454a708a66a06c94a5). No runtime changes, no production CarLife claims, no USB/Android changes, no peer or vehicle transmission. The fixture header is 9 bytes; payload <=256, complete frame <=265, chunk <=4096, retained incomplete input <=264. At most 4360 logical bytes may be present before parsing when a maximum chunk follows a maximum retained prefix; these are logical bounds, not measured heap or a production requirement. The decoder returns structural messages; semantic/session authorization is separate.

## Acceptance tests
Ten new test methods in test_decoding_contract.py use independent fixed wire bytes rather than the encoder or its header constants:
1. Golden vectors for five kinds.
2. All 266 split positions of a 265-byte frame with all 256 octet values.
3. Ordered bytewise input interspersed with empty feeds.
4. Exact 4096-byte chunk with 264 retained bytes, yielding 456 ordered frames.
5. Oversize unsigned big-endian length declarations including 0xffffffff.
6. All 251 unsupported kind octets.
7. Each magic byte corrupted; no implicit resynchronization.
8. Invalid chunk type or size after partial input; terminal failure and clearing.
9. Returned payload survives buffer reuse and close.
10. Partial tail EOF and explicit close; terminal rejection.

Existing tests already cover randomized fragmentation, coalescing, valid-then-invalid atomic failure, all truncated prefixes, session transitions and reconnect isolation. Expected 77 session tests and 548 distinct aggregate checks if CI passes. Test method counts are not subtest counts. No benchmark or real protocol interoperability result claimed.

## Remaining production gates
Verified target-specific framing/schema, direction, length/endian rules, authorized receiver handshake, bounded transport integration and actual vehicle interoperability evidence. No formal advancement or merge; physical gates NOT RUN.
