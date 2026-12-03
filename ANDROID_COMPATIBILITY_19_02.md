# 19.02 — Android compatibility matrix (offline LAB candidate)
Owner field deferral recorded at 5fc71e1121114c98be8cc222c764b270096511bb; no physical test, no acceptance credit, no change to release policy. 19.01 is deferred. The exact parent has source audit 47060997344 PASS. Phase 18 reconciliation passed all three CI checks. Current product is an offline debug foundation, not a working CarLife adapter.

## Build envelope and evidence matrix
Checked source configuration compileSdk=35, targetSdk=35, minSdk=29; probe manifest min=29,target=35. Release disabled. The product APK gate rejects native libraries, so ABI labels do not establish CPU speed or compatibility; installation on every architecture remains unverified. Existing phone model preserves ABI order and detects missing/conflicting evidence. Existing design API mapping in PHONE_CAPABILITIES_07_01.md: SoC label requires API31+, thermal status API29+. No new Android platform API executed here.

| Android API | Current build declaration | Actual device outcome |
|---|---|---|
| 28 and below | Below minSdk | NOT RUN; current APK minimum excludes these |
| 29–30 (Android 10–11) | Within declared build range; SoC model unavailable via API31 field | NOT RUN |
| 31–32 (Android 12/12L) | Within declared range; SoC field may be available | NOT RUN |
| 33–34 (Android 13–14) | Within declared range | NOT RUN |
| 35 (Android 15) | Target and compile SDK | NOT RUN |
| 36+ | Additional platform-behavior review required, not an install ceiling | NOT RUN |

Test axes: SDK 28..36; five ABI fixtures (unknown, arm64-v8a, armeabi-v7a, x86_64, x86); USB feature declaration unknown/false/true; three permission states; two scan roles = 810 synthetic combinations. Independent host/accessory evidence cannot substitute for each other. Feature declaration false with an observed candidate is contradictory, not usable; unknown or conflicting SDK, stale generation, empty/ambiguous scans, absent permissions never enable readiness. Even all fixture prerequisites present cannot authorize projection. Nine additional SoC/low-RAM combinations deliberately do not influence USB authority. No OEM or SoC performance assumptions. Eight test methods, existing session/consolidated workflows discover automatically; CI pending. No new dependency, permission, runtime adapter or workflow. Existing probe build may run as part of consolidated CI; no manual rerun requested.

## Physical acceptance deferred
When owner resumes field testing, first execute D02-01. For each separately verified phone, record sanitized manufacturer/model, OS/API and build version, ABI list, SoC if available, accessory/host declarations, actual role/port/cable, permission grant/deny/revoke, install/launch, enumeration, open/close, detach and reconnect. Android 10–15, later versions, diverse OEMs and SoCs remain unverified; choose available test devices, never imply universal support. No device result or measured performance populated here. 19.02 full acceptance still deferred. Retain 8/160 formal and 0/7 field; linked verified tasks 144/160 until evidence update.
