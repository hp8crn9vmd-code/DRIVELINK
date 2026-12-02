# DRIVELINK — 18.02 dependency review
Status: LAB inventory implementation verified on code commit; security/license triage OPEN. Do not close 18.02 or approve release. App direct declaration: JUnit 4.13.2 test-only; Kotlin plugin 2.1.10 and AGP 8.8.2 build tools. No new app library, new version or hash. Existing 443 pinned artifact baseline unchanged. New Gradle task reads four resolved runtime/test configurations (direct and transitive coordinates; not full build-tool graph). CycloneDX 1.5 inventory for those resolved Maven components, not final APK/SBOM certification. Separate pinned-component inventory includes build candidates; verified cached POM license declarations are recorded as review required or unknown, not license clearance. Build-only OSV batch query sends public Maven coordinates/versions, not device or user data. Advisory IDs reported; incomplete/paginated/error responses fail rather than report no matches. Findings need triage before release, not automatic upgrades. No app network access. No claim that vulnerabilities are absent or license obligations discharged, nor size improvements. Four Python regression methods and existing strict CI retained. Remote Central availability remains a risk; no retries that accept alternative hashes. No main merge.

## Verified evidence and first-pass triage — 2026-12-02
- Code commit 3484334c498883a5f615d6e2d44e41b4fc38aa62: Android 46950869196 and 46950889281, source audit 46950889247, dependency security 46950889308 succeeded. Four new Python tests passed, all 443 artifact hashes covered. Documentation successor Android 46950991735 and source 46950991496 passed; security 46950991727 failed at Kotlin resolution with HTTP 429 diagnostic. No exact-head security success claimed.
- Downloaded artifact [15643704325](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46950889308/artifacts/15643704325), SHA256 independently matched GitHub digest f355d68c8dad2ee60073ef9df64f552d5b7bd746494473aab1a3fc40f6c51cdf. OSV query timestamp 2026-12-02T19:24:25.530811+00:00. 250 pinned coordinates, 16 flagged coordinates, 62 coordinate/advisory pairs, 61 unique advisory IDs. Zero OSV matches for the four resolved coordinates in the four inspected configurations; not a universal clean bill of health.

| Resolved Maven coordinate | Scope | POM license evidence | OSV matches |
|---|---|---|---:|
| org.jetbrains.kotlin:kotlin-stdlib:2.1.10 | Both app runtime and tests; direct | NO_PINNED_POM | 0 |
| org.jetbrains:annotations:13.0 | Both app runtime and tests; transitive | Apache 2.0 declaration | 0 |
| junit:junit:4.13.2 | Both test runtime only; direct | EPL 1.0 declaration | 0 |
| org.hamcrest:hamcrest-core:1.3 | Both test runtime only; transitive | NOT_DECLARED_OR_INHERITED | 0 |

## Flagged pinned components (all absent from four inspected scopes)
| Coordinate | Advisory count |
|---|---:|
| com.google.guava:guava:32.0.1-jre | 1 |
| com.google.protobuf:protobuf-java:3.22.3 | 1 |
| commons-io:commons-io:2.13.0 | 1 |
| io.netty:netty-codec:4.1.93.Final | 3 |
| io.netty:netty-codec-http:4.1.93.Final | 19 |
| io.netty:netty-codec-http2:4.1.93.Final | 9 |
| io.netty:netty-common:4.1.93.Final | 2 |
| io.netty:netty-handler:4.1.93.Final | 7 |
| io.netty:netty-handler-proxy:4.1.93.Final | 1 |
| org.apache.commons:commons-compress:1.21 | 2 |
| org.apache.httpcomponents:httpclient:4.5.6 | 1 |
| org.bitbucket.b_c:jose4j:0.9.5 | 1 |
| org.bouncycastle:bcpkix-jdk18on:1.77 | 2 |
| org.bouncycastle:bcprov-jdk18on:1.77 | 10 |
| org.jdom:jdom2:2.0.6 | 1 |
| org.jetbrains.kotlin:kotlin-gradle-plugin:2.1.10 | 1 |

Pinned POM license status totals: 153 declared/review required, 54 not declared or inherited, 34 no pinned POM, 9 verified POM not in cache. No final license clearance. Prioritize separately resolving plugin/build-tool graph and identifying exposure paths, reviewing advisory details and compatible fixes, then controlled pin regeneration and negative/positive CI. Do not infer every flagged coordinate is actually used by build tooling merely from presence in the pin set. No version upgrade, checksum changes or new network permissions in this checkpoint. Release remains disabled. Exact APK composition, exploitability, severity and license obligations still open.

## Build exposure follow-up — CI pending
Root plugin classpath resolution now exports selected Maven components and dependency edges separately from four app/test scopes. Validator requires pinned coordinates, both actual plugin implementations, valid edges and reachable nodes; computes deterministic shortest paths, including cycle handling. OSV counts are separated for app runtime, test runtime, root plugin classpath, and outside inspected scopes (the first three can overlap). Four new regression methods. Not an exhaustive inventory of Gradle distribution, SDK, worker/tool configurations, or executable code reachability. No versions or pins changed. Candidate upgrades require actual path evidence and advisory-specific compatible fixes. No license clearance or release approval.

## Advisory-specific containment follow-up — CI pending
- [GHSA-r937-wjx7-w2jp / CVE-2026-53914](https://github.com/advisories/GHSA-r937-wjx7-w2jp): Kotlin Gradle plugin versions below 2.4.20-Beta1 are affected by unsafe build-cache metadata deserialization. Current 2.1.10 is affected by version. Explicitly disable Gradle build caching in project properties, reject opt-in in settings, and add a CI negative control requiring the specific rejection. Existing strict dependency verification unchanged. This is a precaution against task output cache use, not proof the vulnerable Kotlin code path is eliminated and not a vendor patch. Do not reuse untrusted Gradle homes or import external build-cache entries. A compatible patched toolchain still requires evaluation.
- [GHSA-38f8-5428-x5cv / CVE-2026-42585](https://github.com/advisories/GHSA-38f8-5428-x5cv): advisory lists 4.1.133.Final and 4.2.13.Final as fixes for this one Netty HTTP issue. Neither is established safe against all other Netty alerts; verify the complete aligned family and the actual root dependency paths first.
- [GHSA-xxph-c9ww-hj94](https://github.com/google/guava/security/advisories/GHSA-xxph-c9ww-hj94): upstream identifies affected Guava versions and a patched Android edition; do not substitute an Android variant for the current JRE tooling library without compatibility and correct JRE fix evidence.
- Code 228eba7: source audits 46952278370 and 46952263050 succeeded, Android 46952263137 succeeded; Android 46952278482 and security 46952263288 failed resolving Kotlin marker (diagnostic HTTP 429). Security 46952278390 still running at checkpoint. No new hashes trusted. Root build graph, remaining advisory triage and license clearance remain open.
