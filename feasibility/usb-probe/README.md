# 02.01 — USB feasibility: manual descriptor probe

Status: physical test NOT EXECUTED. Phase 01 approved; 8/160 tasks, 1/20 phases, weighted 5%. This is an isolated temporary diagnostic, not the production DRIVELINK app or final toolchain. Java and Android SDK command-line tools chosen to avoid third-party runtime packages in this narrow experiment. Android 10+ (API 29), target 35. No INTERNET, root, AA, ADB, wireless, Accessibility, foreground service, car firmware change, or third-party runtime dependency. No intent filter for USB attachment: manual launch and scan for this experiment. No bytes read or written; no handshake; no screen output. Opening a descriptor can affect the current projection session, so test only parked, with other projection apps stopped, and disconnect if OEM behavior changes.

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
- If car never exposes an accessory to the phone, record evidence and investigate supported OEM/car/phone modes. No spoofing or bypass. Task remains pending until physical evidence is reviewed. No advancement to 02.02 on CI alone.
- Full master plan copy remains pending. Final Android build system selection remains later. No reused reference code, firmware, credentials or external server.
