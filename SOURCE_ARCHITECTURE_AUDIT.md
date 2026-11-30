# Source architecture audit — task 01.03

Date: 2026-11-30. All 15 pinned GitHub snapshots enumerated recursively; every returned tree reports truncated=false. Counts include duplicates between fork/parent and releases, so must not be summed as unique code. Source-extension counts include tests, generated code and tools, not just production code. Build declarations, architecture documents and selected source files examined. This is structural/static analysis, not exhaustive statement-by-statement review or runtime testing. No third-party source copied. All imports remain blocked under THIRD_PARTY_POLICY.md.

| Snapshot | Commit | Entries | Files | Source-extension files | Family |
|---|---|---:|---:|---:|---|
| YegorkaPomidorka/headswap | `366fc4b` | 873 | 756 | 433 | headswap |
| hp8crn9vmd-code/headswap | `9d7d052` | 793 | 682 | 398 | headswap |
| hp8crn9vmd-code/headswap_desk | `a421819` | 916 | 753 | 541 | desktop |
| hp8crn9vmd-code/HSD | `1cc8cd3` | 1313 | 1094 | 906 | hsd |
| hp8crn9vmd-code/carlife | `f9522db` | 1502 | 1312 | 447 | carlife-vehicle |
| hp8crn9vmd-code/CarProjection | `b1ae811` | 180 | 127 | 62 | carprojection |
| hp8crn9vmd-code/CarPToCarL | `2cecbe3` | 591 | 526 | 368 | carptocarl |
| hp8crn9vmd-code/myproject | `ae15bd3` | 841 | 718 | 416 | myproject |
| SadykovIV/headswap_desk | `a421819` | 916 | 753 | 541 | desktop |
| SadykovIV/HSD | `e46710b` | 34 | 31 | 0 | docs-only |
| 674809/carlife | `f9522db` | 1502 | 1312 | 447 | carlife-vehicle |
| aa112901/CarProjection | `b1ae811` | 180 | 127 | 62 | carprojection |
| jjuugk/CarPToCarL | `6c6bd46` | 591 | 526 | 368 | carptocarl |
| hp8crn9vmd-code/myproject / lite-preview-1 | `77baa0b` | 813 | 699 | 407 | myproject |
| hp8crn9vmd-code/myproject / headswap-7-tablet-14 | `ff7bead` | 850 | 727 | 425 | myproject |

## Architectural families and decisions (candidate investigation only)

### HeadSwap (owner/upstream)
- Docs describe vehicle USB accessory/CarLife -> BridgeService -> CarLifeSession -> AA bridge / local head-unit server; reverse touch and audio paths. The link abstraction separates stream transport from wireless multi-socket transport. Protocol/Proto parse messages, diagnostics and PC head-unit test harness are separate. The actual settings.gradle lists :app and :dongle, contrary to the docs' simplified one-module description. Upstream also includes smartbox. No AA server, credentials, wireless transport, dongle, smartbox or debug TCP in production DRIVELINK. Evaluate independent USB session, framing, bounded queues, lifecycle, diagnostics and test-harness concepts under policy. Large orchestration classes are a maintainability risk; do not infer a measured bottleneck.
- Owner/upstream pins differ; do not assume behavior is identical.

### HeadSwap Desktop
- app, separate example projects, desktop-panel SDK and tools. Tree contains BridgeService, CarLifeSession, aa, dex, component and embedded display classes, instrumentation probes. OwnedDesktopDisplay source models explicit resize/release, local VirtualDisplay and a VDM-owned family with display grouping checks. Permission/activation constraints must be established; do not assume arbitrary app hosting is feasible without privileged access. Candidate: independent display ownership and lifecycle, not privileged routes or third-party launcher.
- Fork/parent share the same commit.

### HSD
- Owner fork: :app, :aap-transport, :aap-transport:wire, :desktop-panel-sdk; app also has native CMake path. Architecture doc separates phone apps/desktop, projection session, audio, touch. ProjectionRoute code distinguishes CARLIFE_USB from AA, CarPlay, LAN and wireless. Owner fork CarLifeSession and BridgeService are present. Distinct route does not prove no activation dependency. Exclude AA/CarPlay/ADB/wireless routes; evaluate capability routing and display ownership. Pinned upstream is documentation-only (31 files, zero source-extension files), not newer buildable source; upstream statements are unverified here.

### CarLife
- Vehicle-side Android Java project, C++ CarLife-Vehicle-Lib, DuerOS launcher (core/map-sdk/portrait and other head-unit variants), DSP and integration specs. Actual CCarLifeLib.h separates connection, command, video, media, TTS, VR and control. Reference for receiver expectations and protocol schema, not an Android phone implementation. Do not port complete vehicle launcher, map SDK, virtual shell or OEM controls. Fork/parent share commit. Older protocol compatibility with Honda remains to test.

### CarProjection
- app and minimal plugin; Java, protobuf definitions. MainActivity obtains USB permission and opens accessory streams; MsgProcess consumes them with USB read/write handlers, dispatches video/audio and touch; MediaCodecTool requests screen-capture consent and creates AVC encoder + VirtualDisplay; ForgroundService is AccessibilityService. The inspected path does not require an AA server. Source includes a root check and accessibility fallback, not a proof of universally root-free operation. Do not copy this unlicensed source or use authentication shortcuts; independent lawful implementation only.
- Manifest hardcodes landscape, requests audio privileges and declares accessibility; build uses compileSdk 29, targetSdk/minSdk 19, support-v7 26.1.0, protobuf-lite 3.0.0 and disables release lint failure. Modern permission/lifecycle compatibility, capture protected content, audio capture, touch consent, queue bounds and authentication need separate review. It mirrors screen content; independent restricted five-app car UI is a distinct requirement. Fork/parent share commit.

### CarPToCarL
- app, docs, tools/scripts; CarLife input -> media contracts -> AirPlay/CarPlay output, Bluetooth/network transport. The protocol-module document describes capability dispatch and residual data/tool dependencies; AudioQueueGovernor source has steady and underflow-cooldown states, capacity and reset. Its comment cites AMcar as reference, so component provenance must be checked before reuse. Evaluate general deterministic buffering and capability-based design only. Wireless CarPlay bridge, authentication, hijack and unrelated identity paths excluded. Fork/parent differ; no claim that all revisions match.

### myproject / Lite / 7.0.0
- HeadSwap-derived app and dongle, PC head-unit tests/tools, docs, localized resources. Main and 7.0.0 also contain separate tablet tree, excluded from implementation. Lite launcher source uses orientation-dependent 2/3 column grid, phone app catalog and EmbedHost; not evidence of restricted five-app roster or independent permission-free embedding. 7.0.0 UsbReopenBudget uses single-use recovery on matching permitted accessory. Main TouchCalibration checks corners and center against AA geometry; not general automatic calibration. Evaluate bounded recovery and geometry as concepts; no copied GPL expression. APK release bytes not inspected.

## Proposed boundaries for later architecture task (not final architecture)
Phone setup/permissions -> connection state -> USB transport -> protocol session -> capability discovery -> validated configuration -> render/audio/input adapters -> five-app interface. Recovery owns session state; diagnostics observes; safety policy gates media and vehicle interactions. Keep transport independent of renderer; no forced fullscreen beyond negotiated viewport. Separate pure models/validation from Android resource ownership and UI. Do not create all 25 modules as Gradle projects automatically; decide after feasibility.

## Remaining evidence
Task 01.04: full dependency inventory and version/permission risks. 01.05: USB/session trace and failure paths. 01.06: media/display/input code deeper review. 01.07: requested/applied/measured settings tracing. 01.08: consolidated diagnosis. Phase 02: actual devices, Android permissions, full viewport, latency, stability and five-app capability. This task neither proves feasibility nor runs upstream builds. Full APK analysis, component rights and full master-plan copy pending. All source behavior claims above distinguished from documentation and unverified assumptions. The structural acceptance covers all pinned trees and representative architecture evidence; detailed implementation audit belongs to subsequent tasks.

## Evidence files
- [hp8crn9vmd-code/headswap / docs/ARCHITECTURE.md](https://github.com/hp8crn9vmd-code/headswap/blob/9d7d052b06b9e431ce1571e42f06eed01367897d/docs/ARCHITECTURE.md) — `62d63e6d790073ebbe95f36ed95ebc991591042d` — Documented bridge, lifecycle, protocol and test organization
- [YegorkaPomidorka/headswap / docs/ARCHITECTURE.md](https://github.com/YegorkaPomidorka/headswap/blob/366fc4b924eca063167136f9d2716e250623bea9/docs/ARCHITECTURE.md) — `61fe2a0a5d857e7358a8a0ac8c6e38733479319a` — Upstream architecture document; newer optional hardware/wireless paths
- [hp8crn9vmd-code/headswap / android/settings.gradle.kts](https://github.com/hp8crn9vmd-code/headswap/blob/9d7d052b06b9e431ce1571e42f06eed01367897d/android/settings.gradle.kts) — `1bba02d62bf1fd0c9fbbf4b0806d4dd8ee46d675` — Actual app and dongle Gradle modules
- [hp8crn9vmd-code/headswap_desk / android/app/src/main/java/com/headswap/desk/dex/OwnedDesktopDisplay.kt](https://github.com/hp8crn9vmd-code/headswap_desk/blob/a421819dcbebd4992057820b1b8dc17f54d1ff8e/android/app/src/main/java/com/headswap/desk/dex/OwnedDesktopDisplay.kt) — `7657d9591a21a78c6cd597207df42cc9e618534c` — Display ownership, resize/release, backend selection
- [hp8crn9vmd-code/HSD / docs/architecture.md](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/docs/architecture.md) — `f0ac0c87d1a00fcf925db3c6cf624c26fc8509bc` — Documented desktop-to-projection path
- [hp8crn9vmd-code/HSD / android/settings.gradle.kts](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/android/settings.gradle.kts) — `1a3c104f9015ca8e189c7dd9712767ec1dd48d80` — Actual four Gradle projects
- [hp8crn9vmd-code/HSD / android/app/src/main/java/com/hsd/universal/ProjectionRoute.kt](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/android/app/src/main/java/com/hsd/universal/ProjectionRoute.kt) — `854673c187a96ccedfc4cb8b19754675a35ba66d` — Distinct CarLife USB route
- [hp8crn9vmd-code/carlife / CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/CarLife-Vehicle-Lib/LibSource/include/CCarLifeLib.h) — `cd4db920c6465100e791e900be9e05960956deaf` — Vehicle-side channel module separation
- [hp8crn9vmd-code/CarProjection / app/src/main/AndroidManifest.xml](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/AndroidManifest.xml) — `9d6e948f2787bd7cc514e05dd12624c5a5b6f760` — USB accessory, accessibility service, landscape and audio permission declarations
- [hp8crn9vmd-code/CarProjection / app/src/main/java/com/projection/car/MainActivity.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/MainActivity.java) — `32dd33cd3c4dca2ffb02a77e1f76e7cb20f1e5f8` — USB permission, accessory opening, attach/detach
- [hp8crn9vmd-code/CarProjection / app/src/main/java/com/projection/car/ForgroundService.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/ForgroundService.java) — `5b89ef2d58f1e60092677396586d6b8485150435` — Accessibility foreground service lifecycle
- [hp8crn9vmd-code/CarProjection / app/src/main/java/com/projection/car/MsgProcess.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/MsgProcess.java) — `bb63ddaa62f6eb8e68062af717f9b3acc777c7ec` — USB handlers, screen/audio capture orchestration, touch
- [hp8crn9vmd-code/CarProjection / app/src/main/java/com/projection/car/MediaCodecTool.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/src/main/java/com/projection/car/MediaCodecTool.java) — `68f66d2bbdc7b70bcd371c2e363f1aff1c151c00` — MediaProjection consent, virtual display and AVC surface encoder
- [hp8crn9vmd-code/CarProjection / app/build.gradle](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/app/build.gradle) — `a2cff3ec1a9751f6735cc228b76c638a5cb0f845` — Legacy SDK/build configuration
- [hp8crn9vmd-code/CarProjection / plugin/src/main/java/com/projection/car/MainActivity.java](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/plugin/src/main/java/com/projection/car/MainActivity.java) — `b2d295364c6c3a35d565da09a289baa2a4b6feb1` — Minimal plugin activity
- [hp8crn9vmd-code/CarPToCarL / docs/current/PROTOCOL-MODULES.md](https://github.com/hp8crn9vmd-code/CarPToCarL/blob/2cecbe399f343b7d187b392ebc3db5120471ba53/docs/current/PROTOCOL-MODULES.md) — `c927125d280cafc791c00bca93f9b6f947c528df` — Documented capability routing and media contracts
- [hp8crn9vmd-code/CarPToCarL / app/src/main/java/io/github/shaonialife/carptocar/audio/AudioQueueGovernor.kt](https://github.com/hp8crn9vmd-code/CarPToCarL/blob/2cecbe399f343b7d187b392ebc3db5120471ba53/app/src/main/java/io/github/shaonialife/carptocar/audio/AudioQueueGovernor.kt) — `f6ddfbfd095b9be5c774005de60e4d5b1a047c36` — Queue state and underflow cooldown
- [hp8crn9vmd-code/myproject / android/app/src/main/java/com/yegorkapomidorka/headswap/launcher/LiteLauncher.kt](https://github.com/hp8crn9vmd-code/myproject/blob/77baa0b9e2d0445829cbf060df9bba95e5bcbb88/android/app/src/main/java/com/yegorkapomidorka/headswap/launcher/LiteLauncher.kt) — `6cd7626dfa78af3dd8ada7a5281651bfb51df368` — Orientation-dependent grid, phone catalog and embedded app slot
- [hp8crn9vmd-code/myproject / android/app/src/main/java/com/yegorkapomidorka/headswap/UsbReopenBudget.kt](https://github.com/hp8crn9vmd-code/myproject/blob/ff7beadae3688327b2846b6eaeabb2ae2be5473b/android/app/src/main/java/com/yegorkapomidorka/headswap/UsbReopenBudget.kt) — `1158dff7a91b34a4d3e5f13ed361ef7b79c4e325` — Single-use permission-checked reopen budget
- [hp8crn9vmd-code/myproject / android/app/src/main/java/com/yegorkapomidorka/headswap/TouchCalibration.kt](https://github.com/hp8crn9vmd-code/myproject/blob/ae15bd3750c7da2bc38c4a65295be2ec2b522a53/android/app/src/main/java/com/yegorkapomidorka/headswap/TouchCalibration.kt) — `481df8aa02ab86beba85e81fb72457e6f78a896e` — Five-point touch verification in AA coordinate space
