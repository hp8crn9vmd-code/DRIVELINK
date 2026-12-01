# 06.01 — Screen identity evidence (offline LAB)
Date: 2026-12-01.

## Baseline and plan provenance
637044cde9c7d264aef4ca36a969185ce6f4b2ea: source audit 46725013471, consolidated 46725013477 and session 46725013553 all passed. 598 distinct checks at preceding checkpoint. Rechecked conversation excerpts of owner-supplied plan dated 2026-11-30 14:57:01 UTC and 2026-12-01 10:10:18 UTC: 06.01 تطوير اكتشاف معرفات الشاشة; 06.02 تطوير تحليل معلومات USB; acceptance اكتشاف جميع الخصائص المتاحة دون معلومات مختلقة. Full original plan is not archived. This work is provisional offline preparation, not completion of real screen identification.

## Design
Existing historical media/display audit distinguishes physical screen, receiver frame, viewport and logical layout; none identifies a physical panel. Model in feasibility/session-model/screen_identity_model.py introduces an immutable bounded evidence resolver. The caller supplies observations tagged with a session generation and one of four distinct namespaces: USB accessory, receiver, screen descriptor, receiver-reported screen claim. No discovery adapters or hardware reads. These are fixture source labels, not validated authentication or provenance.
- USB accessory and receiver IDs cannot be promoted to screen IDs.
- No evidence = UNKNOWN; screen evidence = unverified CANDIDATE; conflicting values within any single namespace = CONFLICT and no screen candidates.
- Different namespaces cannot prove equivalence, even with identical values; no cross-session correlation or automatic profile selection.
- Ignore non-current generation observations. Deduplicate exact duplicates; order-independent output.
- Bound fixture inputs to 32 observations and 128 printable non-space ASCII characters per identifier, positive signed-63-bit generation. This conservative test format is not a real hardware ID specification. Unsupported input must remain unavailable until a real adapter is validated.
- Raw values excluded from default repr. They remain in memory and are accessible as result fields; this is not complete privacy enforcement.

## Evidence
Ten acceptance methods cover missing evidence, endpoint/screen separation, unverified candidates, distinct namespaces, conflicts, ordering, stale generations, strict types and bounds, and repr redaction. Expected 137 session-suite methods and 608 distinct host/probe checks; CI pending. No source import or production Android changes.

## Remaining gates
D02-01 through D02-07 NOT RUN. Actual USB and authorized receiver capability observations must precede real identifier acquisition, validation, stability testing, privacy review and profile matching. Do not use serial numbers or geometry as a fabricated stable panel identity. No CarLife transmission, firmware change, merge, ROAD authorization or formal task credit. Approved 8/160 remains unchanged.
