# 18.08 — Comprehensive security review / LAB candidate

Parent 29de45258828a8ada8769297ef1b9558cb171f40 reconciles 18.07 verified runtime fc1b482ec93dd19548aea71d9cbfd4b4bc1aa0d6. Parent documentation CI pending at branch creation. No main merge, formal approval, field readiness or ROAD activation.

## Threat model and review scope
Protected assets: current synthetic USB consent/permission, generation-specific retry and recovery authority, bounded payload, explicit granted display area and motion safety, private encrypted historical hint, diagnostic consent, dependency integrity and variant isolation. The current application is an offline fixture only; all fixture identifiers, clocks and grant flags are supplied by a serialized local owner. They are not authenticated Android or receiver evidence. Treat malformed, stale, duplicated, cross-owner and out-of-order inputs as untrusted. Current launcher Activity is exported solely for MAIN/LAUNCHER; no runtime USB adapter, Internet permission, receiver transport or actual application launch authority. Source manifest exact check, APK package/permission and marker gate, strict dependency checksum negative control, independent pin coverage, diagnostic sink guard and earlier LAB tests are defense layers, not proof of secure release.

| Boundary | Review / residual risk |
|---|---|
| Permission and retry callback ownership | Identical value tickets were accepted across independent owners. Fix below. External adapter must authenticate callback origin and map exact in-process ticket; do not accept reconstructed tickets. |
| Clock and consent | Current negative consent/denial must retire authority even with regressed time. Positive invalid-clock callback remains invalid; foreign callback cannot mutate owner. |
| Display/motion | Fail closed on unknown or stale grant, OEM takeover and unknown motion; actual receiver evidence absent. |
| Transport | Bounded FIFO and terminal disposal tested; actual USB handles/protocol not verified. |
| Recovery | Historical hint never grants launch authority; AES-GCM, exact live record, expiry and deletion required; Android Keystore/AtomicFile and process death not verified. |
| Diagnostics | Explicit consent, bounded allowlisted events and release on exposure loss; real Android lifecycle/privacy review pending. |
| Build/supply chain | Strict pins and independent coverage, advisory results limited to reported matches; external rate limiting and dependency updates require review. APK marker checks are not full merged component/DEX isolation proof. |
| Resource lifecycle | LAB logical cleanup and host thread tests; ART, native descriptor, physical receiver tests pending. |

## First remediation
Use reference identity for exact pending PermissionTicket and RetryTicket rather than data-class equality; fields remain useful for fixtures but do not grant authority. Controller checks retry ticket identity before denial or clock mutation; current exact-ticket consent withdrawal still cancels even with regressed time. Independent current authority-loss events must be delivered by the eventual authenticated adapter, not inferred from foreign callback data. Current begin consent loss blocks even when timestamp regresses; exact pending complete denial also retires on regressed clock. Positive regressed timestamp still rejected. Keep normal expiry precedence and fresh binding requirements. Six new JVM test methods cover value-equivalent tickets, copies, foreign denial/clock injection, current rollback revocation, and controller recreation. No new permissions, dependencies or ROAD code. CI pending; no claim of confirmed exploit against actual Android or vehicle.

## Release blockers
No formal approval: real USB receiver protocol, authenticated permission/connection callbacks, actual display capability/area and safe driving state, Android lifecycle/process-death behavior, real application integration, security/privacy and physical resource/performance evidence remain outstanding. Review actual merged APK components and ROAD code isolation in subsequent 18.08 batch. A successful LAB build cannot waive these gates. Do not mark comprehensive review complete until scoped negative tests and review evidence verified.
