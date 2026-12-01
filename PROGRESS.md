# Engineering progress

Phase 01 approved and merged in PR #8; 8/160 tasks, 1/20 phases, weighted 5%.

02.01 USB probe built; physical evidence deferred (PR #9).
02.02 APK independence static gate and host policy checks passed; actual runtime deferred (PR #10).
02.03 synthetic session model 29/29 tests passed; actual CarLife handshake deferred (PR #11).
02.04 synthetic viewport and touch geometry model passed 32 host tests; real receiver viewport deferred. No physical dimensions or compatibility inferred. Stacked draft branch; no dependent acceptance or merge. Phase 02 go/no-go blocked until mandatory physical gates pass. Full Master Plan V3.0 verbatim copy pending. Tablet excluded.

02.05: owner-expanded cooperative display negotiation model passed 21 host tests; actual fullscreen/OEM cooperation deferred. Approved progress unchanged.

02.06: OEM coexistence coordinator passed 12 host tests and all four workflows; hardware deferred. Approved progress unchanged.

02.07: five-app host eligibility policy and LAB extension passed baseline five-app push and PR workflows; actual runtime deferred. Approved progress unchanged.

02.07 extension: owner approved LAB/ROAD separation; offline simulation added, Android packaging isolation and physical gates pending.

02.08: consolidated review and two regression fixes prepared; CI pending. NO-GO for phase acceptance; physical gates remain open.

Phase 02 consolidated CI: 8/8 successful at 3c0d66b5945d98c9434d22d09c39bad75d8f71d8; field gates remain pending. Owner approved provisional Phase 03/LAB scheduling exception. 03.01 proposed architecture graph and validation prepared; CI pending. Approved progress remains 8/160 (5%).

03.01: all four workflows successful. 03.02: provisional contract reference and tests prepared; CI pending. Physical gates and approval unchanged.

03.02 corrective head workflows observed successful (5 runs). 03.03 LAB state reducer prepared; CI pending; no physical acceptance.

03.03: all eight workflows successful. 03.04: LAB event dispatcher and nine tests prepared; CI pending. No field acceptance.

03.04: all eight workflows successful. 03.05: bounded LAB recovery planner and nine tests prepared; CI pending. Physical gates unchanged.

03.05: all eight workflows successful. 03.06: Android Kotlin foundation and separate debug flavors prepared; CI pending. ROAD disabled, physical gates pending.

03.06 build failed; 03.07 JDK selection and quality gates prepared, CI pending. No APK acceptance yet.

03.07 correction: both Android builds reached size gate and failed; both source audits passed. R8 shrink correction pending verification.

03.07 correction verified: four CI runs passed, LAB 18447 bytes, ROAD 18431 bytes. 03.08 provisional report and three regression tests prepared; CI pending. Full acceptance blocked by documented gates.

03.08: all eight workflows passed. Owner authorized isolated Phase 04 preparation. 04.01: pure Kotlin LAB USB lifecycle reference and seven tests prepared; CI pending. No hardware acceptance.

04.01: four CI runs passed. 04.02: isolated Kotlin USB discovery snapshot reconciliation and eight tests prepared; CI pending. No actual USB discovery.

04.02: four CI runs passed. 04.03: LAB permission policy and nine tests prepared; CI pending. No real grants or hardware acceptance.

04.03: four CI runs passed. 04.04: LAB bounded byte FIFO and eight tests prepared; CI pending. No actual USB transport or performance measurement.

04.04: all four CI runs passed. 04.05: integrated LAB controller and eight tests prepared; CI pending.

04.05: all four CI runs passed. 04.06: isolated retry policy and six tests prepared; CI pending; controller integration remains open.

04.06: all four CI runs passed. 04.07: retry integration, empty-copy optimization and four tests prepared; CI pending.

04.07: all four CI runs passed. 04.08: final LAB review, fixes and three regression tests prepared; CI pending; physical gates open.

04.08: four CI runs passed. 04.09 extra: bounded public API retry helper and audit report prepared; CI pending; broader hardening remains open.

04.09 follow-up: fix four mock targets, review all 12 workflows, improve shared path triggers and SDK fallback; CI pending.

04.09: corrective CI 8/8 passed; official Gradle distribution digest pinned; new CI pending.

04.09: Gradle pin CI 6/6 passed; candidate dependency metadata collection added, independent review and permanent strict gate pending.

04.09 security follow-up: committed SHA-256 metadata and strict verification plus negative tamper acceptance test observed at 48963067d7467e483c889eb9ef405c3b9b3cec0d. Five PR workflows completed successfully (Android foundation 46605677581; Dependency Security Verification 46605677567; Source audit 46605677642; USB feasibility probe 46605677654; Phase 02 consolidated feasibility 46605677661). Independent upstream provenance review remains pending; checksum verification is not signature verification. Physical gates remain open; approved progress unchanged at 8/160 (5%).

04.09 CI hardening evidence: all direct external uses in 13 inspected workflow files pinned to full commit SHAs. Four security workflow actions pinned from upstream v5/v6 refs in commits 00029a7 and 37c8460. At 37c846086f8942a60be586a9c2b82dd3b752c80f all five PR workflows passed, including fresh dependency baseline reproduction (46607330998) and strict Android build (46607330978). This does not establish publisher signature provenance or audit transitive action code. Physical acceptance remains pending; approved progress 8/160 (5%).

## Master Plan V3.0 reconciliation checkpoint
Owner supplied the original 37-section plan. Original Phase 02 tasks are: 02.01 actual USB mechanism; 02.02 connection without Wi-Fi debugging; 02.03 independence from Android Auto; 02.04 independent CarLife session; 02.05 Honda allocated viewport; 02.06 fullscreen feasibility; 02.07 temporary OEM menus; 02.08 app, voice and recovery constraints. Existing synthetic evidence and branch labels do not establish acceptance of these tasks. All eight remain pending physical evidence. Supplementary 04.09 carries no original task credit. Next required acceptance gate is 02.01 actual USB mechanism on physical devices. Exact full plan archival remains pending.
