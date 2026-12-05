# 02.01 — USB feasibility: manual descriptor probe

Status: physical test DEFERRED — owner currently has no Android phone. APK build and host checks succeeded. Phase 01 approved; 8/160 tasks, 1/20 phases, weighted 5%. This is an isolated temporary diagnostic, not the production DRIVELINK app or final toolchain. Java and Android SDK command-line tools chosen to avoid third-party runtime packages in this narrow experiment. Android 10+ (API 29), target 35. No INTERNET, root, AA, ADB, wireless, Accessibility, foreground service, car firmware change, or third-party runtime dependency. No intent filter for USB attachment: manual launch and scan for this experiment. No bytes read or written; no handshake; no screen output. Opening a descriptor can affect the current projection session, so test only parked, with other projection apps stopped, and disconnect if OEM behavior changes.

Official reference: https://developer.android.com/develop/connectivity/usb/accessory and https://developer.android.com/reference/android/hardware/usb/UsbManager . Build tools: https://developer.android.com/tools/aapt2 and https://developer.android.com/build/building-cmdline .

## Hardware steps
1. Obtain the signed test APK and SHA256SUMS from the successful GitHub Actions artifact; check hash when possible. Ephemeral debug signing, not a release; uninstall an earlier probe if signing keys differ. Install on the Android phone, not the vehicle or iPhone. No ADB needed.
2. Park safely; use a known data cable and the vehicle data/projection USB port. Stop other phone projection apps. Open the probe manually, scan without cable, then connect and scan. If the car requires normal OEM selection of its CarLife mode, use only its supported UI.
3. If exactly one accessory appears and it is the intended vehicle, request USB permission. Grant only if intended. Scan again after permission. If there is no accessory, multiple accessories, or denial, do not try to open.
4. Tap Open-close once; the worker rechecks current accessory and permission, opens and immediately closes descriptor, without reading or writing. Record exact status. Unplug, scan again. If safe, repeat once and record result. No indefinite retry. If OEM functionality is affected, unplug and stop.
5. Copy report and provide vehicle model/year and firmware (if visible), phone model/OS, data port and cable observations, whether Android Auto and debugging were off, and any observed car UI response. Do not share serials, contacts, keys, or private device identifiers. No automatic log upload; clipboard only.

## Acceptance boundary
- CI: compile, eight host policy assertions, sign/verify APK and artifact. CI cannot confirm device installation or USB.
- Hardware: baseline no accessory, car attachment recognized, user permission confirmed via hasPermission, descriptor acquired and closed, disconnect observed; record repeat and exceptions. Unconfirmed permission or null/exception is not success. Descriptor open does NOT prove protocol compatibility or independent CarLife session; these belong to subsequent tests. No claim that USB accessory is the only possible phone mode.
- If car never exposes an accessory to the phone, record evidence and investigate supported OEM/car/phone modes. No spoofing or bypass. Task remains pending until physical evidence is reviewed. No acceptance of 02.01 on CI alone. Owner-authorized deferral permits preparation of independent offline work for later tasks, but not execution claims, dependent integration acceptance or phase 02 approval. See ../../DEFERRED_TESTS.md.
- Full master plan copy remains pending. Final Android build system selection remains later. No reused reference code, firmware, credentials or external server.

## Lifecycle hardening (2026-12-01)
Permission wait expires after 30 seconds; detach cancels pending request; unique callback tokens reject stale responses. Open delay is reported after 10 seconds, not a guaranteed cancellation of a blocked Android call. No retry while worker is active. Added four host token assertions; all 12 host assertions passed in run 46659544816. Device acceptance must additionally exercise timeout, detach during permission, late callback, repeated requests, rotation/destruction, and stalled open. Host assertions do not validate Android lifecycle or broadcast delivery. Runner pinned to Ubuntu 24.04. Physical acceptance remains deferred.

## Verified build evidence
2026-12-01: PR run 46659544816, tested merge a578aba10f774e7e782326561bd97f20d018cea4 (head 5acc1c3b021702fb12d401ea03461976dd0aeced). Ubuntu 24.04.5, Java 17.0.21.1; 12 host assertions passed; APK compiled, signed (v3), alignment checked, SHA256SUMS generated; artifact 15494561487 uploaded. Source audit run 46659544892 passed. Node 20 action deprecation warnings remain; update only after upstream SHA and runtime review. No Android lifecycle or hardware acceptance claimed.

## Node 24 migration evidence
USB probe run 46659984544 passed all 12 host assertions, APK signature verification and artifact upload (15493098622), using checkout 3d3c42e5aac5ba805825da76410c181273ba90b1 and upload-artifact cf430e030ddbb5b0abf93d22962f4752f3646cd9. No Node 20 deprecation warning observed in that job. Source audit checkout migration committed separately at 7b6e6f0a821dc0da24b3351af833e46e2c62a9a3; validation pending. Other workflows not exhaustively inventoried.

## Lifecycle verification gate (2026-12-01)
CI run 46660555144 tested commit 49ae077f78a3aaed54ea48dfc94199c8ef08067c in synthetic merge e1e3656: 25 host assertions passed, APK signature verified, artifact 15493244079 uploaded. Source audit run 46660555374 succeeded. The host tests cover exclusive lease ownership, stale release and token matching; they do not execute Android callbacks.

| ID | On-device scenario | Required observation | Status |
| --- | --- | --- | --- |
| LC-01 | Ignore permission prompt for 30 seconds | PERMISSION_TIMEOUT; controls recover; late callback cannot consume a new token | NOT RUN |
| LC-02 | Detach while permission is pending | Cancellation and fresh enumeration; stale callback ignored | NOT RUN |
| LC-03 | Deny then request again | No descriptor open without current permission | NOT RUN |
| LC-04 | Recreate Activity during open | No overlapping descriptor opens; new UI refreshes after lease release | NOT RUN |
| LC-05 | Open call exceeds 10 seconds | Timeout logged; no retry until worker actually returns | NOT RUN |
| LC-06 | Detach during open | Descriptor closed if acquired; error or abort reported; fresh enumeration | NOT RUN |
| LC-07 | Destroy Activity during open | No destroyed UI update; lease released only after worker completes | NOT RUN |
| LC-08 | Reconnect after completion | Manual rescan and permission recheck; no automatic protocol traffic | NOT RUN |

Record Android version, device, receiver, exact APK SHA256 and sanitized timestamped report for each case. Test only while stationary. If an open remains blocked, do not force another open; stop testing and record the failure. No protocol/display compatibility or phase acceptance inferred from CI.

## Diagnostic history validation (2026-12-01)
Verified source 4acc40236740c5626b349a1705e90767523c7ab9: all eight workflows succeeded; consolidated #102 (46685797305) and USB #121 (46685798199) logs confirm 53 Java assertions and 26 Python APK tests, double build, static independence gate and checksum checks. 444 distinct phase-02 host checks. Consolidated artifact 15506107945; standalone artifact 15510100067. Process-local history is bounded to 12000 characters, whole-line truncation is marked, clipboard uses central history. Activity recreation and actual callback/report refresh remain physical tests, not proven by host checks. History does not survive process death. No physical acceptance. This documentation commit is subsequent to the verified source.

## 0.2 field stability observation candidate (2026-12-03)
New foreground-only, user-started 60-second monitor samples current enumeration and current permission at one-second intervals, records initial/changed states and every tenth sample, and stops on pause/destruction, manual stop or time/sample limit. Explicit detach broadcasts logged separately. Permission and manual open controls blocked during monitoring; no automatic request, open, stream I/O or protocol bytes. Launcher-only manifest intentionally retained to isolate stability from attachment-filter changes. Popup mitigation is a separate planned experiment. State changes are samples, not exact physical disconnect times. If popup pauses Activity, monitor ends and logs reason; do not bypass Android UI. APK version 0.2 debug; CI and on-device behavior not yet verified. Stop on OEM malfunction, never drive during testing.

## 0.3 attachment-routing experiment
Register only Baidu/CarLife via Android's USB_ACCESSORY_ATTACHED intent and XML resource (manufacturer/model, no version constraint; https://developer.android.com/develop/connectivity/usb/accessory). The exported Activity treats attach action as an untrusted hint and ignores extras; re-enumeration only, no automatic permission request, open, stream or handshake. singleTop delivery observed via onNewIntent when applicable. Monitor unchanged: pause stops it, manual restart required. Log pause/resume to separate UI lifecycle from detach. Test parked with USB debugging off, accept OS app selection for this probe only, no permanent default needed, no Open-close. Compare popup and detach events; attachment registration does not guarantee transport stability. Static verifier checks compiled activity/filter/resource identity and exact XML; candidate build/device results pending. No production approval.
