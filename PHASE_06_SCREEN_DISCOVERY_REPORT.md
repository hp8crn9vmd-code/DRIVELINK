# 06.08 — Screen discovery integration and review (offline LAB)
Date: 2026-12-01.

## Verified checkpoints
All 21 checkpoint workflow runs for PRs #44–#50 were rechecked and completed successfully. Each base SHA matches the previous head; all seven remain draft, unmerged and mergeable at review.

| Task | Tested head | Focused run | Audit run | Consolidated run | Distinct checks |
|---|---|---|---|---|---:|
| 06.01 | dd419a63f7840c7ce4e2eaff735ddda7bbbca4b1 | 46725686765 | 46725686821 | 46725686556 | 608 |
| 06.02 | b74ea13cfc3df1d0eba5f90e37da4bf707056c39 | 46726342648 | 46726342576 | 46726342786 | 618 |
| 06.03 | 8a7182e0bc57671f2e021ae483c7941675ba2f06 | 46726870277 | 46726870049 | 46726870661 | 628 |
| 06.04 | 9f7101edb5acc0e5b7ca122e6898892ffb3f4da7 | 46727557895 | 46727557811 | 46727557930 | 638 |
| 06.05 | 1daabe23561411233f49a6e45c2a1c176310af74 | 46728137064 | 46728136419 | 46728136613 | 648 |
| 06.06 | e5207aa45b6da85aa5aa5e2498064733247a36f2 | 46728679321 | 46728679104 | 46728679217 | 658 |
| 06.07 | d46d21bab74646f0ea36690a2fbae9cbc070c648 | 46729363561 | 46729363512 | 46729363483 | 671 |

Baseline 06.07: 187 session, 63 viewport, 9 integration methods; 671 distinct host/probe checks (not the sum of repeated workflow executions). Original approved plan remains 8/160.

## 06.08 integrated acceptance
Ten methods in feasibility/integration/test_screen_discovery_integration.py:
1. Independent identity, USB, DLS1, media and counter evidence, without endpoint-binding assumptions.
2. Portrait, landscape, square, ultrawide and nonstandard frame shapes with separate canvas/panel dimensions.
3. Byte-fragmented handshake, no premature declarations.
4. Per-domain conflicts and suppression of unverified identity.
5. Host/accessory scan-state matrix, no projection authorization.
6. Dynamic revision changes and stale touch rejection in the existing layout model.
7. 500 seeded frame/area/layout combinations; preserve OEM exclusions.
8. 500 sequential reconnects; reject stale USB, media, counter and area evidence.
9. Terminal events with explicit cross-owner retirement by the test harness.
10. Read-only evidence reports and no activation authority.
Expected 19 integration methods, 187 session methods, 681 distinct aggregate checks; CI pending. No new production implementation. Seeded subcases are not counted as distinct methods. Stress scenarios do not establish throughput, latency, memory or hardware reliability.

## Review findings and limitations
- Session, area and layout owners are independent, serialized models. The harness explicitly coordinates attach/detach; a production lifecycle bridge, ordering, endpoint binding and concurrent cancellation remain unimplemented. A protocol terminal event does not automatically retire a separate AreaOwner.
- Screen descriptor observations can be evaluated independently by resolve_identity; classify_discovery does not yet ingest them as physical screen identity. Neither a candidate nor matching session numbers establish verified identity.
- DLS1 is synthetic, not CarLife. No real USB enumeration adapter, receiver descriptor parser, screen metadata, negotiated area, codecs, audio routes, touch limits or measured display FPS are available.
- Static boundary defect found in session_model.py: Session._time accepts at most MAX_ID-1000, but attach(MAX_ID-1000) sets deadline=MAX_ID. A subsequent tick(generation, MAX_ID) raises ValueError instead of expiring the session. Existing lifecycle contract explicitly expects rejection of MAX_ID-999, so correction requires reconciling that boundary contract and adding regression coverage. Record as open; do not silently change the established contract in a discovery integration test PR.
- Full exact original Master Plan V3.0 not archived. Phase 06 tasks recovered as conversation reference only.

## Gate decision
Offline integration preparation, pending CI. D02-01 through D02-07 remain NOT RUN. On-device stationary diagnostic evidence must precede production acceptance; no sending DLS1 to the receiver. No runtime integration, compatibility claim, merge, formal progression or change to 8/160. Next review: verify CI, address the clock-boundary defect separately, and record final LAB checkpoint with open field gates.

## Final correction review — 2026-12-01
06.08 tested head 36f8b1636146463b05700ceb6b88a00d2b061c32: audit #591 (46729992141) and consolidated #197 (46729992149) both passed. 19 integration methods, 681 distinct checks. All 23 phase checkpoint workflows passed at these revisions.
- Clock defect: allow monotonic event times through MAX_ID, require a complete initial 1000 ms interval for attach, and saturate renewal deadlines at MAX_ID. Expiration wins over messages/authorization at the deadline. Reject invalid attach atomically. The historical test that rejected every event above MAX_ID-1000 is revised deliberately; that restriction now applies to attach only. Five new regression methods. This is a synthetic numeric-boundary policy, not a real Android clock or timing guarantee.
- Lifecycle gap: a new serialized DiscoveryOwner wraps Session and shares one area/layout revision. Terminal events, including timeout and malformed messages, automatically retire area and layout; replacement resets revision; no layout before ACTIVE. New missing, conflicting or invalid region evidence removes the old layout. Touch mapping checks current generation/revision and ticks before mapping; stale events cannot change current state. Ten new integration methods, including 500 owner reconnects. No actual input delivery.
- The original independent model classes remain available for their unit tests; callers must use the coordinator consistently for the new lifecycle contract. No concurrent Android event bridge, transport cancellation, endpoint binding, real screen discovery, permission, or runtime activation. Fixture properties are historical snapshots, not live authority; timer events must be delivered by the harness.
Expected 192 session methods, 29 integration methods and 696 distinct aggregate checks, pending CI at the correction revision. No hardware measurement or performance benchmark.
D02-01 through D02-07 NOT RUN. Full original plan archive missing. No production phase approval, merge or formal progress increase; 8/160. Offline closure requires successful correction CI.

Final LAB verification: correction head 3d94fafd662f2760a943ee74189a5dac26588e36; session #111 (46730722241), audit #600 (46730722004), consolidated #203 (46730721657) all completed successfully. 192 session and 29 integration methods; 696 distinct aggregate checks. Phase 06 offline checkpoint closed; physical gates D02-01–D02-07 NOT RUN, production integration and merge pending; formal 8/160 unchanged. Original phase 07 task sequence recovered from user message dated 2026-11-30 and recorded separately in PHASE_07_RECOVERED_PLAN.md. Full master plan remains unavailable.
