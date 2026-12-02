# DRIVELINK — 17.08 LAB usability/accessibility/safety
Status: LAB code verification passed; physical/device acceptance and formal approval remain separate gates. Five new JUnit methods plus corrected OEM replay regression. 13 fixtures × 3 motion states × 2 freshness × 2 directions × 2 OEM states = 312 policy combinations. Explicit localized status and tile labels, live-region text equivalent for noninteractive diagram, no duplicate accessibility focus, skip unchanged legend updates. Reject ambiguous preview coordinates even when one overlapping tile is blocked. Record observed revisions during OEM ownership to prevent replay after release; unseen delayed observations still require an authenticated real adapter and session freshness. No real projection, actual touch dispatch or application launch. No new dependency or ROAD change.
 
## Acceptance matrix (targets, not measured device results)
| Check | Target | Evidence required | Status |
|---|---|---|---|
| Palette text pairs | contrast >= 4.5:1 | JUnit RGB computation | VERIFIED_LAB_FIXTURE_ONLY |
| Outline pairs | contrast >= 3:1 | JUnit RGB computation | VERIFIED_LAB_FIXTURE_ONLY |
| Logical targets | phone >=48dp, car >=64dp | contract + geometry tests | VERIFIED_LAB_FIXTURE_ONLY |
| Motion / OEM policy | zero unauthorized video preview or real action | policy matrix | VERIFIED_LAB_FIXTURE_ONLY |
| Screen reader | each control named, logical focus, no duplicate announcement | TalkBack recording on phone, Arabic and English | NOT_RUN |
| Text scale 100/150/200% | no truncated actionable label | device screenshots with measured bounds | NOT_RUN |
| Physical receiver | no clipping/overlap, reserved areas preserved | measured receiver bounds and stationary screenshots | NOT_RUN |
| Touch and motion | zero out-of-grant actions and no video while moving/unknown | controlled stationary device and simulated motion evidence, no road video test | NOT_RUN |
| Usability | five target tasks completed, errors/time recorded | consented stationary user test, report raw counts | NOT_RUN |

Native button theme contrast, actual font rendering, device accessibility, response time, heat, power and real safety behavior are not established by the synthetic tests. Do not claim usability certification or field acceptance. No main merge.

## CI closure
17.08 LAB code CI verified on `a61fa4f834909c504d541f476c233c63089deda1`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46942360704), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46942360662), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46942360589) all passed. Documentation successor `02edde48d31c66ca62c9b0e5981f3da4c408a6b9` also passed Android 46942604583, security 46942604903 and source 46942604538. Phase 17 LAB implementation and code checks 8/8; physical/device acceptance NOT_RUN; formal 8/160; field 0/7; no main merge.
