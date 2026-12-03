# 18.05 — Memory optimization / LAB candidate

Baseline: verified 18.04 runtime code 3234b28b29a6cddd32091a061300ed18a0b81e2f (all 3 checks passed). Parent e10b0a7f87c0d3b192eb9ba9a7c1044bbe90724f is documentation-only reconciliation, separate CI still running at branch creation. No main merge or ROAD activation.

## First measured-by-design resource bound
UsbTransport previously allocated a ByteArray(capacity) in its constructor and retained it through close; default 65,536 bytes, upper bound 1,048,576. Even the synthetic privacy scan controller that never opens a transport retained this array. Change to lazy per-open-session payload allocation on the first valid non-empty accepted offer; reject stale/closed/invalid/full requests and zero-length requests before allocating. Reuse the single array through subsequent offers/drains, preserve FIFO capacity, wipe on drain/close and drop reference on close. No buffer pooling, no growth policy, no thread/permission/dependency change. Ownership remains single-threaded. Reallocation across sessions and first-offer allocation latency are trade-offs; allocation failure remains an unhandled JVM resource failure, no guarantee about GC or zeroization of all memory copies.

| Scenario | Prior retained payload bytes (source-derived) | Candidate expected |
|---|---:|---:|
| Constructed, idle | 65536 | 0 |
| Open, no accepted nonempty data | 65536 | 0 |
| Active after first nonempty accepted data | 65536 | 65536 |
| Closed | 65536 | 0 |

Expose exact retainedPayloadBytes on LAB transport and controller, not heap, RSS or allocation profiler measurements. Six new tests verify no allocation for empty/rejected events, 10000 transfers / 40960000 bytes with reuse, 1000 generation cycles, max bound and integrated detach/revocation. Existing random FIFO and safety tests retained. CI pending. Source-derived baseline is not a measured device RAM saving; GC timing, allocation rate, peak heap/RSS and sustained performance must be measured separately. Continue 18.05 with reproducible comparative host measurements and hardware test plan; no field or formal acceptance.
