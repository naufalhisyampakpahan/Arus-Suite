# Arus 1.4 — CAD direct-edit increment
## Changes
- Curve sketch now has a select/drag mode. Closed profile handles also support direct dragging. White points are endpoints, blue points arc midpoints or cubic Bézier controls; control guide lines and selected coordinates are drawn. A shared explicitly closed final/start endpoint moves together.
- Bounded 100-entry undo history, redo, Ctrl+Z/Ctrl+Y/Ctrl+Shift+Z, undoable extrusion height and offset. Pointer cancellation restores pre-drag draft; history is session-scoped, not a general persistent feature history.
- Local coincident/collinear segment diagnostics: highlight the offending segment, show the reason and disable extrusion on obvious invalid geometry. The precise OCC validation still runs for self-intersections and exact geometry. Preview area remains approximate.
- Masterplan 2.0 and native FoehnCraft v2.3.0 inventory: 61 IDs in 23 categories; conservative coverage status. No claim of full FoehnCraft GUI parity.
- Compact offline updater accepts original 1.2 complete preview or 1.3 update. Source integrity/rollback preserved, projects and runtime untouched. Native Windows execution not confirmed.

## Verified
- Actual clean-install Chromium scenario: line+arc, invalid drag to collinear midpoint, undo, redo, keyboard recovery; cubic Bézier control drag yields exact analytical area 600 mm² and volume 18 cm³ at 30 mm extrusion, explicit-closing endpoint drag/undo, native slot/ellipse and rectangle width lock. All passed.
- First clean test failed when synthetic slot clicks ran during layout transition (screenshot revealed different clicked Y and inclined slot). Test now waits for completed CAD state and canvas resize; subsequent targeted clean run passed. Not evidence of a native volume error.
- Existing full native regression suite 70/70 and 2/2 dedicated compact-update tests passed separately. Linux filesystem updater tests only.
- General constraint solving, multiple contour curves, direct cut/join on arbitrary face, full feature history, mesh/flow/post extensions remain open; next sprint prioritized via MASTERPLAN-2.0.md.

- All 20 baseline fictional persona browser tasks re-run against the installed 1.4 source: **20/20 passed**. See QA-1.4.json. This is regression evidence, not human usability validation.
