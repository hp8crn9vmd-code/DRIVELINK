# DRIVELINK — 18.01 least privilege review
Status: LAB candidate; CI pending.

## Current scope
Only app/src/main/AndroidManifest.xml exists. Both debug flavors inherit it: no declared Android permission, one exported MainActivity with MAIN/LAUNCHER, backup disabled. ROAD remains disabled; the separate feasibility USB probe is not a product APK. Source manifest check is deliberately exact for the current baseline; any future manifest or overlay requires a reviewed change to the contract. Existing aapt2 APK permission gate still verifies both built packages and rejects extra permission output. No runtime request APIs were added.

## Changes
New source manifest gate rejects new uses-permission variants, components, queries, backup/export changes, extra filters and manifest overlays. Three new Python regression methods run under existing CI. Two new Kotlin tests cover explicit observed authority loss, cancellation of pending permission tickets, revocation of existing synthetic grant, stale event rejection and fresh binding requirement. The observer is a pure LAB function; no authenticated Android callback or actual foreground integration. Real USB device permission is distinct from manifest permissions; eventual adapter must request device-scoped consent in foreground, recheck permission immediately before open, and close on loss. Existing manifest and verification metadata unchanged.

## Remaining gates
Actual merged component inventory, device permission denial/revocation, app foreground/background lifecycle, process death, receiver consent and actual USB access are not validated. No root, accessibility workaround, network permission, background service or new dependency. No main merge.
