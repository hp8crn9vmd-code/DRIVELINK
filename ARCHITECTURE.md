# DRIVELINK architecture — 03.01
Owner approved provisional Phase 03/LAB work before physical Phase 02 gates. This changes scheduling only, not evidence or ROAD acceptance. Baseline 3c0d66b5945d98c9434d22d09c39bad75d8f71d8; all eight Phase 02 workflows succeeded. Seven field gates remain open.
## Proposed module graph
- usb: no module dependencies
- protocol: usb
- connection: protocol
- screen_discovery: protocol
- capability: screen_discovery
- profiles: no module dependencies
- auto_config: capability, profiles
- adaptive_display: auto_config
- video: adaptive_display
- input: adaptive_display
- audio: protocol
- apps: no module dependencies
- voice: apps
- recovery: connection
- optimization: video, audio
- settings: auto_config
- compatibility: capability
- fallback: compatibility
- diagnostics: no module dependencies
- security: no module dependencies
- platform: no module dependencies
- controller: connection, video, input, audio, voice, recovery, optimization, settings, fallback, diagnostics, security, platform
- phone_ui: controller
- car_ui: controller
Dependency arrows mean logical dependency, not Gradle modules or implemented APIs. Proposed Kotlin, coroutines, Android platform adapters and Compose phone UI; validate toolchain and boundaries before choosing versions. Controller owns session lifecycle; engines communicate through typed contracts, generation/revision and bounded queues. USB only vehicle transport; no AA, root, wireless debugging or external hardware. OEM grants and actual capability evidence required. Requested/supported/applied/measured remain separate. LAB is offline only, cannot launch apps or access vehicle I/O; ROAD excludes LAB fixtures at build time (future APK verification). No runtime switch. Security and diagnostics cross-cutting; platform adapters injected, no dependency from domain to Android concrete APIs intended; graph is provisional logical ownership, refine in next tasks. Five apps only; no arbitrary touch injection. Video requires verified parked state in ROAD. No actual Android implementation, benchmark, build isolation or interoperability established by this document.
## Acceptance
Validate manifest shape, unique modules, dependency existence and acyclicity, profile constraints. Actual module boundaries and APK isolation remain later gates. No merge or release authorization. 
