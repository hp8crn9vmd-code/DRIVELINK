# Source audit — task 01.01

Date: 2026-11-30. Candidate sources only; the two originally attached repositories have not been positively identified. No code copied or upstream repositories changed.

| Repository | Pinned commit | README evidence / possible relevance |
|---|---|---|
| [YegorkaPomidorka/headswap](https://github.com/YegorkaPomidorka/headswap/commit/366fc4b924eca063167136f9d2716e250623bea9) | `366fc4b924eca063167136f9d2716e250623bea9` | CarLife 2.0 USB/AOA bridge; depends on Android Auto head-unit server. |
| [hp8crn9vmd-code/headswap](https://github.com/hp8crn9vmd-code/headswap/commit/9d7d052b06b9e431ce1571e42f06eed01367897d) | `9d7d052b06b9e431ce1571e42f06eed01367897d` | Same documented Android Auto dependency; owner copy. |
| [hp8crn9vmd-code/headswap_desk](https://github.com/hp8crn9vmd-code/headswap_desk/commit/a421819dcbebd4992057820b1b8dc17f54d1ff8e) | `a421819dcbebd4992057820b1b8dc17f54d1ff8e` | Separate Android desktop and touch projection; requires detailed permission/dependency audit. |
| [hp8crn9vmd-code/HSD](https://github.com/hp8crn9vmd-code/HSD/commit/1cc8cd3a60d415c1d776e8139f8933090e508cfb) | `1cc8cd3a60d415c1d776e8139f8933090e508cfb` | Successor to Desktop; CarLife USB path and activation dependencies require audit. |

All four full commit SHAs were independently fetched through GitHub and matched the selected branch snapshot. README observations are not runtime test results. HeadSwap Lite identity is unresolved. The original two references must be confirmed before approval. Licensing and reusable-code decisions are deferred to task 01.02; no code reuse is approved. No physical device or benchmark tests performed.
