# 05.08 — Phase 05 offline protocol testing and acceptance report
Date: 2026-12-01.

## Evidence reconciliation
All 20 PR-triggered workflow runs for the following seven pinned checkpoints were rechecked through GitHub and completed successfully. Counts are distinct host/probe methods and assertions, not the sum of repeated CI jobs or subcases.

| Task | Commit | Session run | Audit run | Consolidated run | Aggregate |
|---|---|---|---|---|---:|
| 05.01 | 3273a344bcdf9abc2a21d1e2c1cd65f013821ff0 | — | 46714186787 | 46714186877 | 528 |
| 05.02 | 7c267bb08c45ef81b92c44db9daee89950388b8a | 46720079717 | 46720080098 | 46720079616 | 538 |
| 05.03 | 52c058dc61040c2eb9b643a46e690f51dc93b6b2 | 46721345270 | 46721345077 | 46721345358 | 548 |
| 05.04 | 1584673b16d1ae51c0d7498e1a5e014d15f3d5b8 | 46721770633 | 46721770691 | 46721770829 | 558 |
| 05.05 | bb6e218eac890e9e71737f14583a8eb05449691f | 46722325946 | 46722325988 | 46722325985 | 568 |
| 05.06 | 8ecdaaf3adeddaf4f87816b414189f0e3ed90103 | 46722822573 | 46722822504 | 46722822505 | 578 |
| 05.07 | f5fb0e3861dcfc86cdc336bc68f7e1f8f1ad150c | 46723493359 | 46723493270 | 46723493278 | 588 |

05.01 is historical reference documentation, not an exhaustive receiver contract. The catalog has nine service identifiers, three source-backed schemas (one unbound), and six partial entries; 19 pinned evidence identities matched at its checkpoint. 05.02–05.07 are acceptance tests of the existing synthetic DLS1 model, not an implementation of CarLife.

## Integrated acceptance
Ten additional tests in feasibility/session-model/test_protocol_integration_contract.py:
1. 1,285 kind/length pairs with independent byte oracle and decoding.
2. 300 combinations of two-way VERSION and CAPABILITY+READY split points.
3. 500 seeded full sessions using encoder, randomized segmentation, geometry and heartbeats.
4. Same-feed malformed-header precedence versus STOP in separate feeds.
5. Semantic failure after valid capability/READY clears geometry and blocks continuation.
6. EOF at 32 partial handshake positions; clean frame boundary excluded.
7. Valid heartbeat cannot revive expired session.
8. 45,500 heartbeats delivered in bounded chunks, with empty retained buffer at each boundary.
9. 500 alternating clean/failed session generations with stale event rejection.
10. Structural decoding does not establish semantic version compatibility.

Expected 127 session methods and 598 distinct host/probe checks after CI. Subcases are not new methods. CI pending for this revision. No runtime changes, third-party import, hardware traffic, or performance benchmark.

## Remaining mandatory gates
- Recover exact original 160-task Engineering Master Plan V3.0 archive; README and PROJECT_STATUS explicitly mark it missing. Do not treat the extracted Phase 05 titles as the complete governing plan.
- Complete Phase 02 physical acceptance using authorized phone and target receiver, USB diagnostic evidence and endpoint role determination.
- Obtain receiver-specific authorized handshake, actual wire framing, supported schemas/channels, version rules, integrity and authentication requirements. DLS1 must never be sent to a car.
- Implement and test actual bounded transport, cancellation, concurrency, backpressure, resource cleanup, receiver interoperability and measured configuration; synthetic geometry and timing are not applied or measured hardware settings.
- Review security, license and release evidence before formal approval or merging.

Disposition: offline preparation only; original approved progress 8/160 (5%), no merge or production phase advancement. If CI succeeds, record a final offline checkpoint, then resolve the plan and physical gates before selecting further production tasks.
