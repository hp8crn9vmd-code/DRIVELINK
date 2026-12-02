# Phase 14 — دمج التطبيقات الخمسة
Recovered excerpt attributed to prior assistant output 2026-11-30 14:57:01 UTC and matching user-provided plan copy 2026-12-01 10:10:18 UTC, focused retrieval 2026-12-02. Two matching retrieved excerpts; full original message was not exposed. Other retrieval results and abbreviated website do not contain this section. Treat as recovered excerpt wording, not a verified full archival original. Weight: 5%.

| Task | Recovered title |
|---|---|
| 14.01 | إنشاء طبقة إدارة التطبيقات |
| 14.02 | دمج Phone |
| 14.03 | دمج WhatsApp |
| 14.04 | دمج YouTube |
| 14.05 | دمج Google Maps |
| 14.06 | دمج Google Assistant |
| 14.07 | اختبار الصلاحيات والسلامة |
| 14.08 | اختبار التنقل والتكامل والتحكم الصوتي |

Recovered acceptance criterion: إثبات الوظائف المدعومة لكل تطبيق وعدم تقديم وظائف وهمية.

## Engineering continuity (new recommendations, not original wording)
Start 14.01 by auditing existing five-app and Android LAB/ROAD models and avoiding duplicate implementation. Fixed allowlist Phone, WhatsApp, YouTube, Google Maps, Google Assistant. Separate installed, visible, launchable, declared integration, verified operation and actual permission evidence; fail closed on absent or conflicting evidence. No arbitrary app launch, invented intents, hidden API, call or message access without permission, actual account data or voice capture. Respect OEM priority, USB-only architecture and stationary-only video presentation. Preserve app-owned state; no claim to resume playback/navigation or read messages unless supported and tested. No physical app integration demonstrated. D02-01–07 NOT RUN; formal 8/160 unchanged; no merge.