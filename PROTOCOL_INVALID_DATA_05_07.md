# 05.07 — Offline invalid data acceptance (not production implementation)
Date: 2026-12-01.

## Verified baseline
PR #41 at 8ecdaaf3adeddaf4f87816b414189f0e3ed90103: session #80 (46722822573) 107/107 including ten lifecycle tests; audit #523 (46722822504) and consolidated #163 (46722822505) passed; 578 distinct host/probe checks. Approved original plan remains 8/160.

## Scope
Existing offline DLS1 Session and Decoder fixture only. Structural validation is separate from semantic validation. No checksum or authentication is supplied by this fixture, so structurally valid mutations may decode successfully. No claim that every corrupted payload can be detected. Failure is terminal per decoder; a fresh attach resets state. Atomic rejection of malformed headers applies to a single feed, not previously delivered frames.

## Acceptance suite
Ten methods in feasibility/session-model/test_invalid_data_contract.py:
- 500 seeded valid streams with randomized chunks, compared with an independent whole-stream slicing oracle.
- All 88 single-bit mutations of the fixed VERSION frame, classified against that oracle.
- 2,000 seeded invalid headers split at random boundaries.
- Valid frames followed by a malformed header: atomic rejection within a feed.
- Reject nonempty control payloads in ACTIVE.
- All 256 nonempty READY payload sizes in READY.
- 500 cycles at the 264-byte retained-input limit followed by an oversized chunk.
- 500 random invalid prefixes followed by valid frames; no resynchronization.
- Failed session cannot be reactivated by valid suffix or grant.
- 500 repeated failure/reconnect cycles; stale generation ignored and fresh negotiation required.

Expected 117 session test methods and 588 distinct host/probe checks if CI passes. Seeded cases are reproducible; subcases are not counted as distinct test methods. This is not coverage-guided fuzzing, a proof of memory safety or a performance benchmark. Buffer assertions measure logical retained bytes only.

## Production gates
Obtain receiver-specific evidence for actual framing, length limits, integrity mechanisms and malformed-data rules. Implement bounded allocations and queues, deterministic failure handling, transport cancellation and diagnostics without sensitive payload logging. Verify on authorized hardware before enabling actual transmission. No runtime or Android/USB changes, merge or formal advancement; physical gates NOT RUN.
