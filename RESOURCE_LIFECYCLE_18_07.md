# 18.07 — Resource lifecycle and leak prevention / LAB candidate

Parent 412cd065a0d9f94f55221f18599bf213dd960fbe reconciles verified 18.06 runtime ded659171b985874743f5a2b6f4a6be580604db6. Parent documentation/evidence CI was still running at branch creation. No main merge or ROAD activation.

## Initial resource inventory and boundaries
| Resource | Ownership and release | Current evidence / remaining risk |
|---|---|---|
| Synthetic USB payload | UsbTransport bounded lazy buffer; zero and dereference on close | Existing LAB stress; terminal controller disposal added below |
| Synthetic candidate and permission/retry tickets | Serialized controller; detach/invalidate | Terminal disposal clears authority independently of discovery observations |
| CleanDetach proof | Controller generation/token identity | Explicit disposal must not create or retain a clean detach proof |
| Diagnostic journal | View consent; clear/disable releases queue | View exposure loss clears journal; synthetic controller was previously retained until view collection |
| Display layout / draw state | Per-view owner, fixed cache; Android owns view lifetime | Inspect activity recreation, detach and actual GC retention on device; no explicit native receiver surface |
| Private hint file and input/output streams | AtomicFile with bounded read/use and finish/fail write | File deletion failure explicit; Android runtime evidence required |
| Expiry task | One logical callback owner, cancellation, removeOnCancelPolicy | Process-wide ScheduledThreadPoolExecutor currently lazy but has no explicit shutdown; review separately; no claim worker is released |
| Android Activity / ScrollView listeners | View-local closures | Actual lifecycle/GC not tested; no evidence of external static view retention in reviewed paths |
| Real USB device handles, audio/video codec, sockets, coroutine jobs | Not present as active hardware engines in these runtime paths | Do not claim real resource cleanup, projection, process death, or vehicle acceptance |

## First implementation
UsbController.close() is an idempotent terminal owner boundary. Set terminal flag first, discard recovery proof, cancel retry and permission bindings, wipe and release active FIFO, invalidate discovery at maximum sequence. Later observations/callbacks cannot revive that instance. This is not a clean detach. New owner instances are independent synthetic sessions; any future asynchronous hardware dispatch must bind callbacks to the exact owner, not only reused fixture generation/token values. Phone LAB diagnostics now constructs a controller only on first consented simulated scan and closes/dereferences it when consent is disabled, window exposure is lost or view detaches. Reset fixture selection and scan sequence with owner disposal. No real USB manager, permission, additional timer, new dependency or ROAD change.

Four new JVM regression methods verify terminal close with queued bytes and 10000 repeated close calls, pending permission/retry cancellation, clean detach proof retirement, 1000 independent owner lifecycles with 4096-byte synthetic buffers. Existing tests retained. CI pending. These tests verify explicit logical ownership/retained byte counters, not Java/ART GC, native descriptors, Activity leaks, or process-death cleanup. Continue 18.07 with scheduler lifecycle and actual Android acceptance protocol.

## Device acceptance outline — not executed
Use matched APKs and physical device; record PID/OS, repeated lifecycle and recreation sequences, actual memory/resource samples (PSS/RSS when reported, threads and descriptors when accessible to authorized local tools), process death and restart, cleanup failures and repeated open/close. Separate baseline drift/GC noise from retained resources. Do not infer real USB resource release from synthetic counters. Preserve safety and privacy gates; no formal or field approval.
