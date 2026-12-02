# DRIVELINK — 17.02 offline phone interface
Status: LAB software verification passed; physical UI and formal review pending. Builds on verified LAB identity 17.01.
Native Activity content with flavor-specific implementation: LAB scrollable bilingual onboarding, connection, four evidence levels of settings and diagnostics; ROAD retains disabled notice only. Scenario button cycles five explicit offline fixtures (empty, denied, error, reconnect, handshake ready), resets to empty on Activity recreation. No persistent or real connection claims. Unknown settings are not editable. No permission, transport, dependency, release or network changes.
Design uses system font scaling, logical RTL, accessible headings, minimum 48dp control, dark/light palettes, system inset handling for API 29+. Actual layout, screen-reader, large text, contrast of native button, and rotation require device testing. The current mock settings and diagnostic rows are read-only; integration with measured settings engines remains a later adapter task. Tests cover the pure presentation contract, not UI instrumentation.
Formal approval and field gates unchanged. No main merge.

## CI closure
17.02 LAB CI verified on `45df7e1c1598b07ee38fc0d5d32d5bbc4ff07edc`: [Android](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073248), [security](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073266), [source audit](https://github.com/hp8crn9vmd-code/DRIVELINK/actions/runs/46935073251) all passed. Next: 17.03 offline first-setup journey. Formal 8/160; field 0/7; no main merge.
