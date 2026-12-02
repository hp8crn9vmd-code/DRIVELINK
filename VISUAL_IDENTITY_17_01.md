# DRIVELINK — Visual identity 17.01
Connect. Adapt. Resume.

Status: offline implementation candidate; CI and review pending. No claim of device or vehicle rendering.

## Identity
Original restrained, high-contrast charcoal/teal system, with a daylight variant. No copied Android Auto or OEM layouts, icons, or assets. The brand wordmark is DRIVELINK in uppercase system sans-serif. Use system Arabic fallback and scalable sp typography; no added font or runtime dependency. Proposed design choices are reviewable, not owner-approved.
- Dark: background #101820, surface #1B2833, text #F4F7FA, accent #57D6C5.
- Light: background #F5F8FA, surface #FFFFFF, text #182630, accent #006B60.
- Status: explicit localized text plus icon; never color alone. Unknown is distinct from unsupported, disconnected and zero.
- Body 16sp, title 24sp, status 14sp; 4/8/12/16/24/32dp spacing. Minimum phone target 48dp; proposed vehicle target 64dp subject to available viewport and field verification.
- Original icon semantics: simple consistent stroke; mirror only directional navigation, never USB, telephone, play, microphone, map or settings symbols. Actual artwork and rendering are subsequent UI work.

## Arabic and English
Use logical start/end throughout, never unconditional left/right positioning. Arabic ar and ar-JO use RTL; English uses LTR. Technical identifiers, units, values and OEM coordinates retain their own semantic direction; the UI adapter must isolate mixed-direction text. Avoid concatenated translated sentences; use resource formatting and preserve font scaling. The pure Kotlin model only implements direction, edge mapping, icon policy and localized status labels, not Android resource localization or live rendering.

## Safety and compatibility
Respect only the granted viewport: portrait, landscape, square, ultrawide, split center. No overlay outside OEM permission; OEM menu revokes interactive scope. Unknown motion retains conservative video policy. No new permissions, network, dependencies, protocol or transport changes.

## Acceptance
Kotlin JVM tests check both palettes against 4.5:1 text and 3:1 outline contrast, reference contrast, invalid RGB, RTL/LTR edges, selective icon mirroring, distinct localized status and design dimensions. CI required at the exact head. Actual Arabic shaping, clipping, font scale, accessibility, icon artwork and five-viewport rendering remain subsequent UI/field checks. No formal acceptance or field gate is advanced by this candidate.
