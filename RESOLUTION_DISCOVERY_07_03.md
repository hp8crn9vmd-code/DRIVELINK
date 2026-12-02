# 07.03 — Supported resolution discovery (offline LAB)
Date: 2026-12-02.

## Verified 07.02 prerequisite
Exact revision 69028d14e797d008b2490186aa0638ab8fabcbab: PR #55, session 46732173991 attempt 4 passed 212 tests (10 codec tests); audit 46732173826 attempt 3 passed; consolidated 46732174114 attempt 3 host and probe passed, including 26 probe methods, 60 Java policy assertions, APK independence, checksum and repeat-build. Distinct aggregate: 716 checks (107 audit + 212 session + 63 viewport + 60 negotiation + 38 coexistence + 65 five-app + 29 integration + 56 probe host suite + 26 probe APK tests + 60 Java assertions). Do not double count repeated test runs. Earlier failed jobs had no steps and missing logs; root cause not proven. No production or physical acceptance.

## Scope
Phase 07 task 07.03 per PHASE_07_RECOVERED_PLAN.md. Adds bounded exact-format resolution analysis using 07.02 codec evidence. Exact integer dimensions and reduced ratio, no orientation swapping or rate/profile/bitrate inference. Explicit separate receiver resolution fixtures, with unknown vs empty, conflicting reports and stale generation isolation. Receiver fixture lists are explicitly complete within that synthetic source, not a real receiver capability declaration. Duplicate reports and identical requests collapse; distinct exact requests remain distinct. Maximum 64 queries/reports/resolutions per list, dimension range 1–16384 is a LAB fixture bound. Encoder candidates remain declarations; no selection, negotiation, physical panel discovery, measurement, configuration or authorization. No actual receiver/phone collection. Common-capability intersection remains task 07.07.

## Acceptance
Ten new offline tests. Expected session 222/222 and aggregate 726; pending CI. Actual Android collector and physical vehicle tests remain pending. Original formal progress 8/160 unchanged; D02-01 through D02-07 NOT RUN. No merge or ROAD acceptance.
