# Third-party reuse policy — task 01.02

Status: engineering policy, not a legal opinion or product license. Product distribution/license selection is reserved for owner decision. No external code, binaries, credentials, certificates, keys, fonts, icons, or proprietary SDKs are approved for import by this audit.

1. All source revisions must be pinned. Every proposed import needs file-level provenance, copyright and license evidence, dependency review, change notices, technical tests and an explicit approval record.
2. Apache-2.0 and MIT: candidates only; preserve applicable copyright and permission notices, include licenses, mark Apache modifications and retain applicable NOTICE attribution. Separate third-party components and trademarks/protocol rights are not covered automatically.
3. GPL v3: private internal use is distinct from distribution. Conveying a covered derivative may require licensing the combined work under GPL and supplying corresponding source under sections 5–6. Do not import GPL code into a potentially closed product until the owner chooses a compatible distribution model or obtains separate permission. Refactoring or rewriting copied expression does not remove obligations. Independent implementation from lawful interface facts and original tests is preferred; document provenance and avoid copied expression.
4. Missing/uncertain license: no copying, modification, redistribution, or use of bundled assets without documented permission or separate valid license. Public visibility and GitHub forks do not supply a general reuse license.
5. APK releases: test behavior only where authorized and safe, record actual byte hash/signature when accessible; no repackaging or extracting reusable code/assets without explicit rights. Published digest is not a byte-level check.
6. No Android Auto identity material, authentication bypass, wireless debugging dependency, or protected car functions; no use of third-party marks implying endorsement. No tablet development.
7. Before any component is integrated, record origin (repository, commit, paths), effective file license and exceptions, notices, dependency/SBOM entries, license compatibility, tests and review. Unknown or conflicting rights fail closed. Before distribution conduct a separate full dependency and artifact license review. If a rights holder or counsel is needed, defer the import.

CI checks inventory completeness, pinned evidence metadata and the deny-by-default policy. It cannot determine legal compatibility or detect all unrecorded copied code.
