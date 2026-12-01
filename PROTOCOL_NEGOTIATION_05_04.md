# 05.04 — Offline protocol negotiation acceptance (not production implementation)
Date: 2026-12-01.

## Verified baseline
PR #38 at 52c058dc61040c2eb9b643a46e690f51dc93b6b2: session #74 (46721345270) 77/77 including ten decoding tests, audit #508 (46721345077) and consolidated #157 (46721345358) successful; 548 distinct host/probe checks. Approved original plan remains 8/160.

## Actual scope
Existing synthetic DLS1 Session, not CarLife. The fixture accepts exactly version payload 01 00; it does not negotiate a range, downgrade, exchange offers, authenticate a receiver, or send a response. An external Boolean test oracle is required after VERSION before CAPABILITY. The fixture uses a 1000 ms per-stage deadline, a generation token, terminal failure and explicit reconnect. These values are not measured or production protocol requirements. No transport, runtime, Android, or hardware changes.

## Acceptance suite
Ten additional test methods in feasibility/session-model/test_negotiation_contract.py:
- Exhaust all 65,536 two-octet version values; exactly one accepted, without authorization.
- Reject wrong version lengths (0, 1, 3, 4, 255, 256).
- Verify fragmented version does not extend deadline until completed.
- Reject version completed exactly at deadline.
- Reject non-Boolean or negative authorization outcomes.
- Ignore early grants; do not cache them.
- Reject every nonempty incomplete capability prefix buffered before authorization.
- Reject version replay before or after authorization.
- Duplicate grant does not extend deadline.
- Terminal failure requires a new generation and fresh grant; stale grant ignored.

Expected 87 session test methods and 558 distinct host/probe checks if all CI succeeds. Exhaustive cases are not counted as distinct test methods. No real negotiation, interoperability, authentication, performance or physical acceptance claim.

## Production gates
Obtain receiver-specific evidence for actual supported versions, direction, version response and fallback rules, authorized handshake, capability negotiation and timeouts before implementing or sending protocol frames. Fail closed on unsupported or unverified inputs. No formal advancement, no merge; physical gates NOT RUN.
