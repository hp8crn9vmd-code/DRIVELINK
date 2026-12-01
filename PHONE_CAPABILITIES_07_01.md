# 07.01 — Phone capability analysis (offline LAB)
Date: 2026-12-01.

## Baseline
Phase 06 correction head 3d94fafd662f2760a943ee74189a5dac26588e36 passed all three workflows, 696 distinct aggregate checks. Closure/Phase 07 plan head a91e6c81d28be76a8000a206fbd4bba47191676d passed source audit 46731075254. Original recovered task 07.01: تحليل إمكانيات الهاتف.

## Public Android API mapping (design, not implemented collector)
- Build.VERSION.SDK_INT and Build.SUPPORTED_ABIS: https://developer.android.com/reference/android/os/Build.VERSION and https://developer.android.com/reference/android/os/Build . Preserve ABI preference order; ABI list is not processor speed. Build.SOC_MODEL added API 31; missing/unknown label remains unknown.
- ActivityManager.getMemoryInfo / MemoryInfo.totalMem, availMem, lowMemory: https://developer.android.com/reference/android/app/ActivityManager.MemoryInfo . System-reported bytes and low-memory flag; not the app's available heap or memory budget. isLowRamDevice is a separate device classification: https://developer.android.com/reference/android/app/ActivityManager .
- PackageManager.hasSystemFeature with FEATURE_USB_HOST and FEATURE_USB_ACCESSORY: https://developer.android.com/reference/android/content/pm/PackageManager . Feature declarations do not establish current role, cable data rate, receiver support or authorization.
- Runtime.availableProcessors: process-available processor count, not verified physical cores or benchmark.
- PowerManager.getCurrentThermalStatus added API 29: https://developer.android.com/reference/android/os/PowerManager . Thermal status is ordinal, not degrees Celsius.
- Future collector must handle unsupported APIs, failures and missing values explicitly, obtain monotonic sample time, avoid privileged calls, hardware serials and sensitive identifiers. No live Android API call is implemented here.

## Offline contract
Reuse 06.07 evidence classifications and add explicit phone/resource fixture origins. Static declarations are resolved per field; conflicting values yield no selected value. Preserve ABI ordering. SoC and thermal fields require the corresponding API level in consistent SDK evidence. Resource reports are atomic snapshots with generation/time; select newest nonfuture sample, deduplicate identical reports, fail closed on conflicting reports at that timestamp. Do not combine fields across resource times. Preserve false/zero, report absent values unknown. No freshness guarantee: callers must enforce a real sampling interval and refresh policy. Matching generation does not authenticate a phone. Bounds are LAB constraints, not universal Android hardware limits. The fixtures are DECLARED, not actual measurements. No processor speed, codec support, projection permission, performance or actual hardware claim.

## Verification
Ten new session-suite methods; expected 202 session methods, 706 aggregate distinct checks if CI succeeds. No dependencies or Android runtime modifications. Device gate: compare live API values on authorized Android 10+ phones (including API 29/30 versus 31+), missing services, memory pressure, thermal changes and API feature differences; retain provenance and verify no impact on permissions or OEM controls. D02-01–D02-07 remain NOT RUN. Full original master plan unavailable; no merge, production acceptance or formal advancement (8/160).
