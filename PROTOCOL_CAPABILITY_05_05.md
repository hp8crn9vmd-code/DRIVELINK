# 05.05 — Offline capability discovery acceptance (not production implementation)
Date: 2026-12-01.

## Verified baseline
PR #39 at 1584673b16d1ae51c0d7498e1a5e014d15f3d5b8: session #76 (46721770633) 87/87 including ten negotiation tests; audit #513 (46721770691) and consolidated #159 (46721770829) passed; 558 distinct host/probe checks. Approved original plan remains 8/160.

## Scope and evidence limits
Existing DLS1 fixture only. A peer-declared six-byte payload contains three unsigned big-endian 16-bit fields: width, height, fps. Fixture accepts width and height 1..4096 and fps 1..60. Geometry is reported, not verified against hardware; accepting it does not establish resolution support, display area, encoder support, frame rate achieved, or applied settings. Authorization must precede capability; READY must follow it to become ACTIVE. No USB, Android, runtime or actual receiver changes.

## Acceptance suite
Ten methods in feasibility/session-model/test_capability_contract.py:
- 343 combinations of boundary values for all three fields.
- Exhaust 196,608 individual unsigned field values (three domains of 65,536, holding other fields valid); not the full Cartesian domain.
- Reject all 256 incorrect payload lengths within the envelope limit.
- Preserve portrait, landscape, square and asymmetric geometry without transposition.
- Independent literal big-endian vector.
- All 16 split positions; no partial geometry or partial-message deadline renewal.
- Reject capability before authorization; capability alone never activates.
- Reject repeated capability in READY and ACTIVE, clearing stale geometry.
- Reconnect requires fresh geometry and ignores stale-generation messages.
- Geometry persists across valid heartbeat and is cleared on terminal events.

Expected 97 session test methods and 568 distinct host/probe checks if CI passes. Subcases not counted as test methods; fixture geometry does not certify physical displays.

## Production gates
Obtain actual receiver capability schema, direction, authorized request/response, screen dimensions, usable area and reserved regions, supported video modes and input/audio capabilities. Distinguish reported, supported, requested, applied and measured evidence. Never infer actual full-screen support from a declaration, manufacture a response or activate an unverified mode. Physical gates NOT RUN; no formal advancement or merge.
