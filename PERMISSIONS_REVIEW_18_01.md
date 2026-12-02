# DRIVELINK — 18.01 least privilege review
Status: LAB code verification passed; actual Android permissions and formal approval remain separate gates.

## Current scope
Only app/src/main/AndroidManifest.xml exists. Both debug flavors inherit it: no declared Android permission, one exported MainActivity with MAIN/LAUNCHER, backup disabled. ROAD remains disabled; the separate feasibility USB probe is not a product APK. Source manifest check is deliberately exact for the current baseline; any future manifest or overlay requires a reviewed change to the contract. Existing aapt2 APK permission gate still verifies both built packages and rejects extra permission output. No runtime request APIs were added.

## Changes
New source manifest gate rejects new uses-permission variants, components, queries, backup/export changes, extra filters and manifest overlays. Three new Python regression methods run under existing CI. Two new Kotlin tests cover explicit observed authority loss, cancellation of pending permission tickets, revocation of existing synthetic grant, stale event rejection and fresh binding requirement. The observer is a pure LAB function; no authenticated Android callback or actual foreground integration. Real USB device permission is distinct from manifest permissions; eventual adapter must request device-scoped consent in foreground, recheck permission immediately before open, and close on loss. Existing manifest and verification metadata unchanged.

## Remaining gates
Actual merged component inventory, device permission denial/revocation, app foreground/background lifecycle, process death, receiver consent and actual USB access are not validated. No root, accessibility workaround, network permission, background service or new dependency. No main merge.

## CI closure
18.01 LAB code CI verified on `d2298199907247b14803dcfe66f535ee5ccc23d2`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46949020269), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46949020754), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46949020319) all passed. Earlier code commit `7e0e271854bcda07392899a0206c7e958bea363f` had failed Android run 46949216945 (Kotlin plugin resolution), with successful security and source audit; its successor changes only seven plan files, and the exact successor passed all three gates. Remote repository availability remains a risk. Actual device permissions, lifecycle and USB access unverified. Exact-head CI and formal approval remain separate gates. Formal 8/160; field 0/7; no main merge.
