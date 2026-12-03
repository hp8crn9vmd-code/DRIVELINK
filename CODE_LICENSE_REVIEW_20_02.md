# 20.02 — Code, dependency, license and privacy review / batch 1

Baseline `614ceb875901fd63575fc548fec76ec805c56591` (PR #174 closure) passed Source audit 47094400909 and consolidated feasibility 47094400823. No main merge. Start task 20.02 on separate stacked draft.

## Source inventory
Non-truncated Git tree at baseline: 684 blobs, 302 Python, 203 Markdown, 68 Kotlin, 32 YAML, 21 CSV, 11 XML, 47 other. Android app Kotlin: main 2, LAB 27, ROAD 2; 30 JVM test Kotlin files; remaining 7 Kotlin files outside these roots. Two manifest paths (app and descriptor probe); no standalone conventional LICENSE/COPYING/NOTICE file; no filename with apk/jar/aar/dex/so/jks/keystore/p12/pem/key/zip suffix. Filename screening is not content or history secret scanning. No submodule/symlink blob mode observed. The 684-row inventory records exact path, SHA, bytes, mode, category and review status. Eight files initially inspected; all other rows explicitly pending. Not an exhaustive code or provenance review.

Source observations: main Activity delegates to flavor PhoneContent; ROAD notice disabled; main manifest has backup false, one exported launcher, no declared permissions. Android debug R8 enabled, release variants disabled, Java 17, minSdk 29 target/compileSdk 35; only explicit app dependency JUnit test-only; root classpath AGP 9.3.1/Kotlin 2.4.21; strict pins and project repository restrictions retained. Existing diagnostic guard scans known sinks, not all exfiltration or secrets. No actual receiver/Android runtime test in this batch.

## License evidence
references/licenses.json: 15 references, 8 copyleft hold, 4 permissive conditional, 3 no-copy; zero approved source imports. No owner product-license selection or distribution clearance; public repo is not a general license grant.
Downloaded historical runtime-license archive 15653394948 from run 46972024335 at b90936c07bf88e6dca25f2389c9b15adf30ce3e9. Local SHA256 independently matched GitHub digest 16ca5a313671faf76940be5cd62e171907348090ea23d5d28ae1893d0e0b0959; ZIP CRC passed, two JSON files read, 310 unique coordinates. Preserve separate build/other, test-only and app-runtime candidate scopes; two runtime candidates are Kotlin stdlib 2.4.21 and annotations 13.0, both Apache declarations, no notice entries in the inspected JAR notice inventory; JUnit EPL 1.0 and Hamcrest New BSD test-only, hashed license entries. Absence in the inventory is not a waiver of notices. Seven engineering categories captured in JSON. All distribution dispositions remain unapproved. Latest prior integrated security artifact 15709576380 at f49fb9f9fd8c07c4a080c538e9d5c8cb75792739 independently verified in 19.08; not a new scan. Historical archive findings are not final APK composition, new OSV results or legal clearance.

## Release blockers / next work
B20-01 product license owner decision and copyright/NOTICE obligations unresolved.
B20-02 independent per-import/code/asset provenance review and license text/notice collection still incomplete; no reuse approval.
B20-03 verify exact current dependency graph and actual packaged bytes; generate release-scoped SBOM/notice evidence; build tool licenses separate.
B20-04 content and history secret scanning, privacy/storage/runtime API and variant isolation review pending; do not report no secrets from filename check.
B20-05 real app/receiver field gates deferred; no ROAD activation or release.
Next inspect runtime Kotlin sources in batches, run bounded source and credential scans without exposing matches, review build/workflow permissions and reproducible packaging. No new runtime code, permission, dependency, formal approval or license choice in this batch. 20.02 remains open and not approved.
