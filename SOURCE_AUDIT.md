# Source audit — task 01.01

Date: 2026-11-30. Candidate sources only; the two originally attached repositories have not been positively identified. No code copied or upstream repositories changed.

| Repository | Pinned commit | README evidence / possible relevance |
|---|---|---|
| [YegorkaPomidorka/headswap](https://github.com/YegorkaPomidorka/headswap/commit/366fc4b924eca063167136f9d2716e250623bea9) | `366fc4b924eca063167136f9d2716e250623bea9` | CarLife 2.0 USB/AOA bridge; depends on Android Auto head-unit server. |
| [hp8crn9vmd-code/headswap](https://github.com/hp8crn9vmd-code/headswap/commit/9d7d052b06b9e431ce1571e42f06eed01367897d) | `9d7d052b06b9e431ce1571e42f06eed01367897d` | Same documented Android Auto dependency; owner copy. |
| [hp8crn9vmd-code/headswap_desk](https://github.com/hp8crn9vmd-code/headswap_desk/commit/a421819dcbebd4992057820b1b8dc17f54d1ff8e) | `a421819dcbebd4992057820b1b8dc17f54d1ff8e` | Separate Android desktop and touch projection; requires detailed permission/dependency audit. |
| [hp8crn9vmd-code/HSD](https://github.com/hp8crn9vmd-code/HSD/commit/1cc8cd3a60d415c1d776e8139f8933090e508cfb) | `1cc8cd3a60d415c1d776e8139f8933090e508cfb` | Successor to Desktop; CarLife USB path and activation dependencies require audit. |

All four full commit SHAs were independently fetched through GitHub and matched the selected branch snapshot. README observations are not runtime test results. HeadSwap Lite identity is unresolved. The original two references must be confirmed before approval. Licensing and reusable-code decisions are deferred to task 01.02; no code reuse is approved. No physical device or benchmark tests performed.

## Additional sources identified from owner screenshot (2026-11-30)

The screenshot lists seven ZIP archives and one APK. Only the names are available; no archive or APK bytes were supplied. GitHub snapshots are candidates, not proven identical to the downloaded archives. No APK installation, execution, extraction, or source reuse has occurred.

| Archive shown | Candidate repository / immutable pin | Initial README observations |
|---|---|---|
| carlife-master.zip | [carlife](https://github.com/hp8crn9vmd-code/carlife/commit/f9522db31a5244b89a2f3f555b2e0ad882b48674) | Apollo-DuerOS vehicle-side CarLife implementation; channel, parsing, audio, video and touch reference. Not a ready phone-side solution. |
| CarProjection-main.zip | [CarProjection](https://github.com/hp8crn9vmd-code/CarProjection/commit/b1ae81117e4baaf809d594fd11af25a0534051fa) | README claims CarLife projection, Android 10+, no root, reverse touch; prioritize feasibility audit, not confirmed behavior. |
| CarPToCarL-main.zip | [CarPToCarL](https://github.com/hp8crn9vmd-code/CarPToCarL/commit/2cecbe399f343b7d187b392ebc3db5120471ba53) | Wireless CarPlay bridge using CarLife+; not a USB-only solution. Media passthrough/channel techniques may be evaluated after license review. |
| myproject-main.zip | [myproject](https://github.com/hp8crn9vmd-code/myproject/commit/ae15bd3750c7da2bc38c4a65295be2ec2b522a53) | Private owner repository; README describes Honda diagnostics, viewport and H.264 modes; depends on AA, Honda compatibility not field-verified. |
| HSD-main.zip | Existing HSD pin | Candidate match only. |
| headswap-main.zip / headswap-main 2.zip | Existing HeadSwap pins | Exact relationship and versions of both archives unknown. |
| HeadSwap-7.0.0.apk | No verified binary source | Request original file; record SHA-256, package/version, signing certificate, manifest permissions and compare against known build if available. Static inspection first; no circumvention of protections. |

All four newly added GitHub commit objects matched their pinned SHAs through the authorized connector. The public CI verifier checks seven public repositories; private myproject is checked separately by the authorized connector and intentionally excluded from anonymous CI requests. No additional cross-repository credentials are requested or stored. The exact original archive revisions and HeadSwap Lite identity remain unresolved. All eight pins are candidates pending final source selection; no license or reuse approval.
