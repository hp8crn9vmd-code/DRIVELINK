# 07.02 — Video codec discovery (offline LAB)
Date: 2026-12-01.

## Baseline
07.01 at 0f8ef57765a46330f77029b80036689594fb41d4: session #115 (46731574287) 202/202, audit #612 (46731574263), consolidated #207 (46731574489) all passed; 706 distinct aggregate checks.

## Official API review
- MediaCodecList(REGULAR_CODECS): https://developer.android.com/reference/android/media/MediaCodecList
- MediaCodecInfo: isEncoder, getSupportedTypes, getCapabilitiesForType, canonical name, alias, hardware acceleration and software-only flags (classification APIs from API 29): https://developer.android.com/reference/android/media/MediaCodecInfo
- VideoCapabilities.areSizeAndRateSupported, getBitrateRange, alignment and performance estimates: https://developer.android.com/reference/android/media/MediaCodecInfo.VideoCapabilities
- CodecCapabilities color formats, profile/level and isFormatSupported: https://developer.android.com/reference/android/media/MediaCodecInfo.CodecCapabilities
- Codec initialization and real format constraints: https://developer.android.com/reference/android/media/MediaCodec
- Android guidance on aliases and performance points: https://developer.android.com/media/optimize/performance/codec
Use regular video encoders for proposed Surface input path; retain decoder evidence separately. Future collector must handle exceptions and unavailable queries, canonicalize alias names explicitly, preserve API scope and exact query format, and never infer hardware acceleration from names. Manufacturer performance estimates do not establish sustained runtime FPS.

## Offline contract
One generation-scoped snapshot of canonical codec/type/role records, with explicit hardware/software flags and surface-input declaration. Canonical records deduplicate only when their normalized evidence agrees; disagreement blocks candidate selection. A request includes MIME, width, height, integer FPS, bitrate in bits/s, optional profile/level. A candidate requires all four explicit positive flags: surface input, exact size/rate, bitrate and format query. Negative evidence rejects, absent evidence remains unknown; contradictory records or flags fail closed. Different requests are not interchangeable. No automatic ranking or fallback, no actual codec instantiation, no actual Android collector. AVC/HEVC and other video MIME values can be represented; no compatibility matrix implied. Query fields are a restricted LAB abstraction of a future surface format, not a complete MediaFormat or proof of profile, level or other format acceptance. Bounds (128 inventory entries, 32 queries per entry, dimensions 1..16384, integer FPS 1..240 and positive signed-32-bit bitrate) are fixture limits, not real codec limits. No fractional rates, time-based freshness policy or authenticated phone identity. Snapshot records are pre-canonicalized; actual alias resolution is not implemented.
Ten acceptance methods include 81 combinations of tri-state checks. Expected 212 session methods and 716 distinct checks, pending CI.

## Device gate
Collect real regular codec list and canonical aliases on Android 10+; record actual query requests/results and exceptions. Test configure/start/output using owned stationary test content, release codec, verify actual encoded dimensions, sustained FPS, bitrate, CPU/memory/thermal behavior, and receiver compatibility independently. No Android Auto, root, wireless or privileged access. D02-01–D02-07 remain NOT RUN; no merge, formal advancement or physical acceptance. Full master plan archive missing.
