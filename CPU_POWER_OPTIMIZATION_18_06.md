# 18.06 — CPU and power optimization / LAB candidate

Parent 56fb65f3651d67c680550b7978506b99a0fdf391 reconciles the verified 18.05 runtime head d87bb04cad6c6efd7460ad6508885bfab2e50436. Documentation successor CI still pending at branch creation. No merge to main or ROAD activation.

Review: existing USB retry has three bounded attempts and no polling loop; local hint scheduler uses a single deferred worker, not periodic polling. Do not change authorization, expiry, or diagnostics privacy to reduce work.

## First candidate
- DiagramRenderState suppresses explicit invalidation only when fixture, immutable layout value and preview presence are unchanged. The diagram renders the same numeric labels regardless of which eligible app occupies the identical preview rectangle. Accessibility description remains independently updated. Changes in grant/layout, OEM, eligibility, preview presence, or fixture invalidate. Framework redraws, including size changes, remain under Android control. Three JVM methods include 10000 duplicate requests, geometry/eligibility change and OEM/preview removal.
- Phone scenario: reuse the fixed four groups and nine text views rather than removing and recreating them per click; compare before assigning text. Compute PhonePresentation once and reuse the connection message for accessibility announcement. Fixed schema checked against PhonePage count. Existing bilingual offline presentation tests retained; real Android view/accessibility behavior still needs instrumentation. No new timer, permission or dependency.
- Source-derived work budget per scenario click: before 1 model for render + 1 for announcement, four group and nine text view creations; after 1 model, zero new group/text views after initialization. For N identical diagram updates after initial state, explicit invalidate requests N before, zero after; not a frame-rate, CPU time, thermal or battery measurement.

## Acceptance measurement plan
Compare baseline and candidate at the same exact fixture, device/API, build variant, screen brightness, refresh rate, thermal state, charger state and workload cadence. Record CPU time for a fixed batch, Android frame timing, thermal status and available energy metric; report missing metrics as unavailable. No claim of device savings without measurements. CI pending.
