# 06.02 — USB information analysis (offline LAB)
Date: 2026-12-01.

## Verified baseline
06.01 at dd419a63f7840c7ce4e2eaff735ddda7bbbca4b1: session #90 (46725686765), audit #546 (46725686821), consolidated #173 (46725686556) all passed. 137 session-suite methods and 608 distinct host/probe checks. Approved original plan remains 8/160.

## Scope
USB_CONNECTION_AUDIT.md and feasibility/usb-probe/README.md distinguish accessory enumeration, host-side device descriptors, permission and actual transport. The existing diagnostic probe is manual; no hardware evidence was obtained. The new pure Python model accepts already-tagged fixture snapshots. It does not query Android, parse live descriptors, establish actual USB roles, identify CarLife, or open any connection.

## Contract
- No snapshot or unavailable enumeration is UNKNOWN, distinct from a completed empty snapshot. ScanScope identifies the API evidence namespace, not an independently measured physical USB role.
- Manufacturer, model and version remain optional metadata. Host numeric VID/PID fields are optional unsigned 16-bit fixture values, not proof of registered IDs or device compatibility. Reject numeric host fields in accessory snapshots.
- Permission is UNKNOWN, NOT_GRANTED or GRANTED; not-granted does not imply a user explicitly denied a prompt. No permission state proves authorization to project.
- One distinct token yields an unverified CANDIDATE. Multiple distinct tokens are AMBIGUOUS even when metadata matches. Exact duplicate records collapse; contradictory records within one snapshot are CONFLICT, without a selected candidate.
- Tokens are opaque session-local fixtures, not serials or persistent identifiers. Ignore mismatched generations. No cross-session matching, same-generation event ordering, or automatic opening.
- Only a unique accessory candidate can produce a USB_ACCESSORY observation for the 06.01 identity resolver. Host candidates cannot be bridged using that namespace. An accessory observation alone never establishes screen identity.
- Bound records to 32 per snapshot; token and metadata lengths to 128 characters. Printable metadata and fixture token restrictions are conservative model choices, not actual USB descriptor limits. Omit token/metadata from default repr; not complete privacy protection.

## Tests and gates
Ten acceptance methods cover missing/empty results, metadata, numeric fields, permission, ambiguity, duplicate conflicts, generation isolation, identity bridge, strict types and limits, and repr redaction. Expected 147 session-suite methods and 618 distinct aggregate checks; CI pending. No runtime changes or external dependencies. Physical gates D02-01 through D02-07 remain NOT RUN. Actual Android enumeration and receiver-specific evidence must be reviewed before any production adapter or profile selection. Full master plan archive missing. No merge or formal advancement.
