# Core interfaces — 03.02
Based on ARCHITECTURE.md at 63e0943a30fc49bff4972bc07830b6a9fe7c491a. Proposed contracts, not implemented Android interfaces.
| Boundary | Request | Result / event |
|---|---|---|
| USB | open/close authorized accessory | transport status, bounded bytes |
| Protocol | negotiate/receive | validated capability or typed error |
| Connection | attach/detach | generation, lifecycle |
| Screen discovery / capability | inspect receiver evidence | supported/unknown |
| Profiles / auto config | select supported profile | proposed settings |
| Adaptive display / video / input | grant and geometry revision | layout, frame readiness, mapped touch |
| Audio | authorized route | focus/readiness |
| Apps / voice | supported action, confirmation | eligibility or refusal |
| Recovery / optimization | fault or measured metrics | bounded recovery or proposal |
| Settings | request | requested/supported/applied/measured separately |
| Compatibility / fallback | evidence | grade or safe fallback |
| Diagnostics / security / platform | redacted event, permission, adapter operation | explicit result |
| Controller / phone UI / car UI | user intent | immutable state snapshot |
Controller is single lifecycle owner. Each ordered control stream has generation, revision, sequence; stale and duplicate events rejected, revision/attach/detach clear pending events. Reference Inbox uses 64 maximum events and 4096 bytes each (fixture limits, not production media sizing); overflow explicitly rejected, caller must recover. Sequence gaps allowed; no delivery guarantee, no concurrent safety, no actual timeout or media path. None means successful mutation, Error means rejection; poll None means empty. Future Kotlin contracts should use sealed results and typed payloads instead of opaque bytes. LAB no vehicle I/O or actual launch; ROAD build isolation and field gates remain pending. No runtime profile toggle. No claim that all 24 interfaces are implemented. 

Detach requires exact integer generation; boolean and floating-point aliases are rejected as stale. This remains a single-owner offline reference.
