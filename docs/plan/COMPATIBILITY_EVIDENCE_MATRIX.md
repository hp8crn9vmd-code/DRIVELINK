# P07 — Compatibility evidence matrix (LAB preparation)
No device verified. This is a dependency and evidence checklist, not a claim of current support. Based on PROTOCOL_REFERENCE_05_01.md (historical pinned E01–E03 rechecked in batch 03) and FIELD_TEST_PROTOCOL.md.
| Target | Current evidence | Required next evidence | Gate |
|---|---|---|---|
| Honda e:NS1 2023 original portrait split | Owner target; no receiver descriptor capture | unique supported USB accessory, permission, open/close without I/O | D02-01 |
| Android API29+ independent runtime | Debug foundation previously built | installation and independent runtime on physical phone | D02-02 |
| CarLife receiver variants | Historical source observations only | authorized receiver-specific handshake and capabilities, no synthetic DLS1 | D02-03 |
| portrait / landscape / square / ultrawide / split | synthetic geometry coverage only | actual canvas and granted/reserved rect, rotation and input bounds | D02-04/05 |
| OEM coexistence | LAB revocation model | real OEM interruption, fresh grant, no reserved-area override | D02-06 |
| Phone | LAB dial intent | public Android route, user confirmation and permission | D02-07 |
| WhatsApp | LAB share intent | supported user-mediated sharing, consent | D02-07 |
| YouTube | LAB checkpoint only | permitted parked-only capture/playback, app API supports seek or report unsupported | D02-07 |
| Maps | LAB destination advice | documented supported navigation intent, no forced task control | D02-07 |
| Google Assistant | LAB focus/voice advice | public supported provider route and consent | D02-07 |
Unknown/denied/ambiguous evidence must never enable a capability. Do not drive to test motion or modify vehicle firmware. No root, AA, wireless debugging, external server or hardware. No exact receiver protocol implementation or new upstream code reuse.
