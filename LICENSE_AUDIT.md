# License audit — DRIVELINK task 01.02

Date: 2026-11-30. Scope: 13 repository snapshots and two release source commits from references/sources.json. Recursive trees were inspected and reported non-truncated. Root LICENSE blobs were compared at exact revisions; identical Git blob IDs were treated as identical license text. GPL v3 sections 2, 5, 6; Apache 2.0 sections 4, 6; and MIT grant plus additional notice were examined. This is engineering triage, not legal clearance.

| Repository / release | Pinned license evidence | Decision |
|---|---|---|
| YegorkaPomidorka/headswap | [GPL-3.0 (version text; file-level designation pending)](https://github.com/YegorkaPomidorka/headswap/blob/366fc4b924eca063167136f9d2716e250623bea9/LICENSE) (f288702) | hold-copyleft |
| hp8crn9vmd-code/headswap | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/headswap/blob/9d7d052b06b9e431ce1571e42f06eed01367897d/LICENSE) (f288702) | hold-copyleft |
| hp8crn9vmd-code/headswap_desk | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/headswap_desk/blob/a421819dcbebd4992057820b1b8dc17f54d1ff8e/LICENSE) (f288702) | hold-copyleft |
| hp8crn9vmd-code/HSD | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/LICENSE) (f288702) | hold-copyleft |
| hp8crn9vmd-code/carlife | [Apache-2.0](https://github.com/hp8crn9vmd-code/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/LICENSE) (261eeb9) | conditional-permissive |
| hp8crn9vmd-code/CarProjection | [NOASSERTION — tree](https://github.com/hp8crn9vmd-code/CarProjection/tree/b1ae81117e4baaf809d594fd11af25a0534051fa) | no-copy |
| hp8crn9vmd-code/CarPToCarL | [MIT](https://github.com/hp8crn9vmd-code/CarPToCarL/blob/2cecbe399f343b7d187b392ebc3db5120471ba53/LICENSE) (bf9abb5) | conditional-permissive |
| hp8crn9vmd-code/myproject | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/myproject/blob/ae15bd3750c7da2bc38c4a65295be2ec2b522a53/LICENSE) (f288702) | hold-copyleft |
| SadykovIV/headswap_desk | [GPL-3.0 (version text; file-level designation pending)](https://github.com/SadykovIV/headswap_desk/blob/a421819dcbebd4992057820b1b8dc17f54d1ff8e/LICENSE) (f288702) | hold-copyleft |
| SadykovIV/HSD | [NOASSERTION — tree](https://github.com/SadykovIV/HSD/tree/e46710b0d20d866e02e07b7432dd6ff60b0d1375) | no-copy |
| 674809/carlife | [Apache-2.0](https://github.com/674809/carlife/blob/f9522db31a5244b89a2f3f555b2e0ad882b48674/LICENSE) (261eeb9) | conditional-permissive |
| aa112901/CarProjection | [NOASSERTION — tree](https://github.com/aa112901/CarProjection/tree/b1ae81117e4baaf809d594fd11af25a0534051fa) | no-copy |
| jjuugk/CarPToCarL | [MIT](https://github.com/jjuugk/CarPToCarL/blob/6c6bd46c85d3fa00577d9e836033d52ce7df44c9/LICENSE) (bf9abb5) | conditional-permissive |
| hp8crn9vmd-code/myproject / lite-preview-1 | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/myproject/blob/77baa0b9e2d0445829cbf060df9bba95e5bcbb88/LICENSE) (f288702) | hold-copyleft |
| hp8crn9vmd-code/myproject / headswap-7-tablet-14 | [GPL-3.0 (version text; file-level designation pending)](https://github.com/hp8crn9vmd-code/myproject/blob/ff7beadae3688327b2846b6eaeabb2ae2be5473b/LICENSE) (f288702) | hold-copyleft |

## Specific findings

- GPL license text is identical across eight references (six repository snapshots, two myproject release commits). Exact SPDX only/or-later designation and file exceptions must be verified for individual proposed imports.
- CarLife (both snapshots) has Apache-2.0. It is a vehicle-side protocol reference; this license does not establish that all protocol rights or third-party assets are available.
- CarPToCarL (both snapshots) has MIT text plus an additional scope notice. Its [NOTICE](https://github.com/hp8crn9vmd-code/CarPToCarL/blob/2cecbe399f343b7d187b392ebc3db5120471ba53/NOTICE) identifies CarDeck provenance, AndroidX/Kotlin (Apache-2.0) and Bouncy Castle. No CarPlay authentication or wireless path will be imported.
- CarProjection (both snapshots): no license/notice candidate found by conventional filename scan of complete trees. [README](https://github.com/hp8crn9vmd-code/CarProjection/blob/b1ae81117e4baaf809d594fd11af25a0534051fa/README.md) describes research/study use, not an explicit general reuse grant. Block copying until permission or valid specific license is verified.
- HSD fork is GPL v3; pinned upstream e46710b is a 34-entry documentation-only tree (root CHANGELOG.md, README.en.md, README.md, docs) without a detected license grant. Do not infer upstream license from fork.
- HSD fork [CREDITS](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/CREDITS.md) distinguishes DriveDeck ownership and other components; [protobuf NOTICE](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/android/aap-transport/wire/src/main/proto/NOTICE.md) identifies aasdk GPL-3.0-or-later. Its [DEX notice](https://github.com/hp8crn9vmd-code/HSD/blob/1cc8cd3a60d415c1d776e8139f8933090e508cfb/android/app/src/main/assets/dex/NOTICE.txt) and [Desktop notice](https://github.com/hp8crn9vmd-code/headswap_desk/blob/a421819dcbebd4992057820b1b8dc17f54d1ff8e/android/app/src/main/assets/dex/NOTICE.txt) identify scrcpy/Kadb Apache-2.0 and Shizuku MIT. [HeadSwap notice](https://github.com/hp8crn9vmd-code/headswap/blob/9d7d052b06b9e431ce1571e42f06eed01367897d/android/app/src/main/assets/dex/NOTICE.txt) notes GPL Desktop-derived pairing code and Kadb. These are maintainer declarations, not independent dependency clearance.
- No binary APKs downloaded, no exhaustive file-header or transitive dependency audit, no product license chosen. Full component-specific review remains mandatory at import and release. The lack of reuse permission is recorded and blocks that source, not independent technical research. No source code imported.

See THIRD_PARTY_POLICY.md and references/licenses.json.
