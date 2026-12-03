# D02-01 — first owner-reported physical USB observation (2026-12-03)

Status: PARTIAL FIELD EVIDENCE — BLOCKED for complete acceptance. Reviewer: source/log consistency review in chat. Owner supplied photographs and text log; raw photos and log are not uploaded. Vehicle context Honda e:NS1 2023 (owner's project baseline); exact firmware, phone model/API, parking brake, port/cable and Android Auto/debugging state not independently documented. Supplied probe artifact 15604541179, source 2001829d58b632938ba372a4963534bbc86147ce; provided APK SHA256 1bddf353407d0798ea9798d24624eeb310ef58dbbc410b6fce3ef3aed074df66. Actual installed file hash not measured on device. Debug signature verified in CI, not a production release.

## Sanitized observations
- Phone screen shows USB Probe 0.1, USB accessory feature true and an initial zero-accessory scan.
- Unique accessory descriptor reports manufacturer Baidu, model CarLife, version string 1.0.0. This is an accessory descriptor string, not a negotiated CarLife protocol or firmware version.
- Permission request at 243906 ms, current enumeration reports permission required, then callback and permission present at 245743 ms.
- Two distinct manual open/close attempts in pasted log: 252086 ms and 253964 ms report OPEN_DESCRIPTOR_ACQUIRED_AND_CLOSED, elapsed_ms=1 and 0 respectively. These are probe-reported rounded operation times, not protocol latency or throughput. No byte I/O.
- Scan count 0 at 254203 ms (239 ms after second close report); repeated zero counts. Accessory detected again at 297074 ms, fresh permission required. Request at 298141 ms cancelled with detach at 298199 ms (58 ms later); zero accessory at 298201 ms and later. Cause and whether cable was deliberately removed not established. Do not infer stable reconnect or a software/vehicle defect.
- OS displays Baidu CarLife no matching installed app dialog. Current probe manifest declares only MAIN/LAUNCHER, intentionally no USB_ACCESSORY_ATTACHED filter. This is consistent with the popup and successful manual discovery, not proof of protocol rejection. Do not click accessory website or install unrelated apps. Any future attachment filter requires separate reviewed diagnostic change, user approval and no automatic byte I/O.
- PROTOCOL_HANDSHAKE=NOT_TESTED and DISPLAY=NOT_TESTED explicitly recorded. OEM screen state not documented.

## Acceptance disposition
| ID | Evidence | Decision |
|---|---|---|
| USB-01 | Running probe and initial zero accessory in photo | Observed, metadata incomplete |
| USB-02 | Unique Baidu CarLife accessory | Observed |
| USB-03 | Explicit user denial not shown | NOT RUN / evidence missing |
| USB-04 | Permission present after request | Observed |
| USB-05 | Two successful open/close results | Observed |
| USB-06 | Accessory disappearance and rediscovery; second permission request cancelled | BLOCKED — stable reconnect and OEM normal not established |
| LC-02 | Permission cancellation on detach logged | Observed behavior; cause unknown |
| LC-01,03–08 | No complete separate scenario evidence | NOT RUN / incomplete |

No physical gate marked PASS. D02-02–07 remain blocked; no protocol traffic authorized, no formal approval change. No new APK, code, dependency or release. Next: establish whether loss was manual or spontaneous and whether OEM remained normal; request device/OS and AA/debugging status. If spontaneous, stop further open attempts and investigate enumeration stability first, only parked and using supported OEM UI. Do not deliberately induce a blocked call. Do not upload raw screenshots or private identifiers.
