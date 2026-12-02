# DRIVELINK — Visual identity 17.01
Connect. Adapt. Resume.

Status: LAB code/resources verified; formal review and physical rendering pending. No claim of device or vehicle rendering.

## Identity
Original restrained, high-contrast charcoal/teal system, with a daylight variant. No copied Android Auto or OEM layouts, icons, or assets. The brand wordmark is DRIVELINK in uppercase system sans-serif. Use system Arabic fallback and scalable sp typography; no added font or runtime dependency. Proposed design choices are reviewable, not owner-approved.
- Dark: background #101820, surface #1B2833, text #F4F7FA, accent #57D6C5.
- Light: background #F5F8FA, surface #FFFFFF, text #182630, accent #006B60.
- Status: explicit localized text plus icon; never color alone. Unknown is distinct from unsupported, disconnected and zero.
- Body 16sp, title 24sp, status 14sp; 4/8/12/16/24/32dp spacing. Minimum phone target 48dp; proposed vehicle target 64dp subject to available viewport and field verification.
- Original icon semantics: simple consistent stroke; mirror only directional navigation, never USB, telephone, play, microphone, map or settings symbols. Eight original vector drawables are supplied; Android rendering and accessibility integration remain subsequent UI work.

## Arabic and English
Use logical start/end throughout, never unconditional left/right positioning. Arabic ar and ar-JO use RTL; English uses LTR. Technical identifiers, units, values and OEM coordinates retain their own semantic direction; the UI adapter must isolate mixed-direction text. Avoid concatenated translated sentences; use resource formatting and preserve font scaling. The pure Kotlin model only implements direction, edge mapping, icon policy and localized status labels, not Android resource localization or live rendering.

## Safety and compatibility
Respect only the granted viewport: portrait, landscape, square, ultrawide, split center. No overlay outside OEM permission; OEM menu revokes interactive scope. Unknown motion retains conservative video policy. No new permissions, network, dependencies, protocol or transport changes.

## Acceptance
Kotlin JVM tests check both palettes against 4.5:1 text and 3:1 outline contrast, reference contrast, invalid RGB, RTL/LTR edges, selective icon mirroring, distinct localized status and design dimensions. CI required at the exact head. Actual Arabic shaping, clipping, font scale, accessibility, icon rendering and five-viewport rendering remain subsequent UI/field checks. No formal acceptance or field gate is advanced by this candidate.

## Local evidence — 2026-12-02
- Source blob matched GitHub: `bcc8dd782ad07ee6c42e3fe6117f11866e93a3fd` at `5614609dd48d2c80addb9ca5f44e1a4a009ba6a9`.
- Kotlin 1.9.0 / JRE 21.0.12: compiled exact source with a standalone assertion harness, executed 106 assertions successfully. This is not the Android Gradle/JUnit suite.
- Minimum text contrast: dark 8.4626431375, light 6.0177200347. On-accent: dark 9.1410980363, light 6.4181249526. Outline >= 3.0 on both surfaces. Checked ar, ar-JO, en, en-US; four invalid-RGB cases; icon and status matrices; dimensions.
- Initial filtered queries returned no runs; subsequent direct check records confirmed source audit and dependency security passed on the earlier code revision. Android build subsequently passed on 2323df4; no field acceptance is claimed.
- Reproduce: `kotlinc android/app/src/main/java/com/drivelink/foundation/design/VisualIdentity.kt docs/plan/VisualIdentityLocalCheck.kt -include-runtime -d /tmp/drivelink-identity-check.jar && java -jar /tmp/drivelink-identity-check.jar`.

## Original vector assets — 2026-12-02
Eight Android VectorDrawable resources in `android/app/src/main/res/drawable/`: `dl_ic_back`, `dl_ic_forward`, `dl_ic_phone`, `dl_ic_map`, `dl_ic_usb`, `dl_ic_play`, `dl_ic_microphone`, `dl_ic_settings`. Original hand-authored paths, 24dp/24-unit viewport, 2-unit rounded stroke and transparent fill. White source stroke is a tintable mask; the future adapter must tint using the selected palette, not render white unconditionally. Only back and forward request auto-mirroring. The future UI must enable RTL layout and use framework mirroring once, not also apply a second manual flip. Icons are decorative or accompanied by localized accessible labels. Touch bounds remain 48dp/64dp independent of glyph size. Static generation checks: 370 assertions covering exact enum coverage, supported path command arities, numeric coordinate bounds, resource names and mirroring flags. Not AAPT compilation, screenshot review, or actual rendering. New assets require Android CI on the updated revision; no acceptance claimed.

## CI closure — 2026-12-02
17.01: LAB code and vector resources verified at `2323df4c7a18e9d12814633aec086bc3b5ab92ff`; [Android build/lint/unit tests](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46934779369), [strict dependency verification](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46934779434), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46934779395) all passed. 129/160 linked, formal 8/160, field 0/7. Next: 17.02 offline phone UI. No main merge.
The Android job passed both debug variants, lint, unit tests, strict checksum rejection and variant checks. Resource compilation is not physical rendering evidence.
