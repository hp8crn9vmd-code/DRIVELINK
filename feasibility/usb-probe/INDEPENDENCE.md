# 02.02 — Offline independence verification

Status: provisional offline work; actual Android/vehicle verification deferred. Based on task 02.01 branch a3ba25285f881e7f5942f42553c59dbe112a3e04. The diagnostic has no protocol exchange or projection UI. It cannot establish that the final product can operate independently or that Honda accepts a CarLife session.

## Executable offline gates
- Build actual signed diagnostic APK against Android API 35, inspect binary manifest via aapt2 and DEX type/class/method references, not just source comments.
- Zero declared permissions, only expected launcher components, no additional payloads, external bundled classes or native libraries. Narrow type allowlist; reject direct networking, shell/process execution, reflection and privileged helper types listed in checker. Direct USB manager method references required. Static inspection is not exhaustive data-flow analysis and cannot establish runtime or OEM independence.
- Exercise actual app permission/open gate in 20 synthetic combinations of enumeration count, permission and busy state; eight existing host assertions retained. These are host tests, not a USB/AOA emulator.
- 13 host tests for artifact verification rules. The verifier checks actual built APK during the build.
- No Android Auto, ADB, Wi-Fi debugging, root, or external runtime libraries added. Build tools and test environment are separate from phone runtime.
- Emulator lifecycle testing not executed; physical USB and independent CarLife handshake not executed. No synthetic handshake bytes presented as CarLife evidence.

## Deferred acceptance D02-02
On actual Android phone and parked target receiver: Android Auto not running, wireless debugging off, no root/privileged helper or additional hardware. Confirm diagnostic installs and launches; then supported independent USB/CarLife session must be demonstrated in applicable subsequent feasibility work, with permission/authorization respected. USB descriptor acquisition alone does not prove that session. Record exact conditions, redacted logs and observed behavior. If not supported, do not bypass security or claim success.

Stacked draft PR depends on 02.01. No merge or task credit until evidence/approval. Approved progress 5%, 8/160. Final Phase 02 gate remains blocked. Full master plan copy pending. Tablet excluded.

## Verified offline evidence — 2026-12-01
- Branch synchronized with 02.01 commit 81f07d3a00ea29559621409274b882c455fe5dde via merge 02d2a21aa81d4ab564c911b5599e160cee4e2e2b; PR #10 remains draft.
- Tested head 511ed63fa06829334728020ccacca4f4593f10c8, synthetic merge bb7a316.
- Source audit #231 (46663411082) succeeded. USB probe #94 (46663410534), job 142698758085: all steps succeeded; 45 Java assertions and 26 Python tests passed; APK signature and static independence gate passed; 65 DEX type references and 15 local class definitions; artifact 15495781876 uploaded.
- Earlier builds #84, #86 and #90 failed manifest inspection. Actual aapt2 output in #90 established the full Android namespace URI; normalization and regression tests fixed it in #94. No acceptance rule disabled.
- Manifest checks now bind expected values to elements, enforce package, activity, export flag, backup flag, SDK levels and USB feature, and reject extra application/activity attributes. Dependency namespace and method restrictions are narrower, not exhaustive behavioral analysis.
- These results supersede the earlier test counts above. Offline verification only; no runtime independence or CarLife handshake established. D02-02 and predecessor field gates remain pending; approved progress remains 8/160 (5%).
