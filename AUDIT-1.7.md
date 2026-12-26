# Arus 1.7 — exact polygon H/V and fixed-point constraints
## Recovery / clean install
Cloud workspace reset. Restored the 1.6 source archive with its recorded SHA-256, ran the complete Linux install using pinned native FoehnCraft 2.3.0, actual CadQuery/Gmsh and MCP. Test-only Playwright and official Chrome for Testing were installed independently. Native package dependencies passed preflight; Windows physical execution is not verified.

## Acceptance / implementation
- Baseline 1.6 GUI cannot choose a polygon constraint or display free-coordinate DOF. Acceptance test failed on absent DOF label.
- Closed polygon now has a discoverable H/V Constraint toolbar and edge selection by clicking a line or choosing its index. H constrains endpoint Y equality; V constrains X equality. FIX stores both vertex coordinates. Direct vertex selection updates the FIX target.
- Exact axis equality graph (disjoint sets) propagates changed coordinates along connected groups. Fixed groups cannot move; conflicting anchors are rejected without altering the prior draft. Over-constrained zero-size/self-intersecting profiles or invalid holes reject the operation. Direct drag and precise numeric vertex edits use the same projection. Existing sketch history records new/removed constraints, and Ctrl+Z / Ctrl+Y works as before.
- DOF count is the number of independent free coordinate groups after fixed anchors, not a general nonlinear geometric DOF or support for tangent/distance/coincident/spline constraints. H/V and FIX metadata is validated server-side and stored with the sketch draft. OCC receives the resolved geometry, validated and built natively. Graph history is draft-local (not a complete parametric feature graph).
- Actual GUI test: slanted four-sided polygon (8 DOF) -> H/V rectangle (4 DOF) -> fix lower-left (2 DOF) -> drag upper-right, adjacent endpoints move correctly, fixed anchor remains. Attempt to join two differently fixed Y groups rejects constraint, then removal/undo/redo works. Save/reload shows 5 constraints and 2 DOF. Native 120×80×30 mm volume is exactly 288 cm³.
- Test exposed ambiguous dropdown item labels/values and disabled-state confusion after selecting the second fixed point. Used unique vertex IDs with explicit human-readable labels, direct vertex selection, and explicit disabled explanations; final full GUI test passed.

## Verification
- 76/76 full native/regression tests (includes strict server constraint persistence and rejection); 2/2 final updater tests rerun including 1.6 baseline, existing projects unchanged.
- JS exact equality graph test verifies propagated coordinate groups, redundant/duplicate/conflicting anchors and fully fixed DOF zero.
- Actual dedicated Chromium constraint workflow passes with conflict rejection, direct canvas edge, undo/redo, persistence and exact OCC solid. Earlier GUI hole drag/endpoint snap and curve/slot/ellipse/width locks passed; all baseline 20 fictional persona workflows passed.
- P04 visual learner: clicked slanted edge directly to add H, then dragged corner with both neighbouring sides tracking; no need type coordinates. Remaining gap: trim/intersections and constraint selection handles.
- P05 boundary explorer: separate fixed points with incompatible Y rejected horizontal, existing graph remained valid. Remaining gap: nonlinear conflicts / more precise visual dependency highlighting.
- P07 precision designer: DOF 8→4→2, saved/reloaded graph and exact native volume. Remaining gap: length/angle/tangent/coincident, face-based workplane, graph across 3D features.
- No new solver feature claimed; native execution unchanged. Next sprint prioritize face workplane, constraint length/angle or mesh controls and numeric validation, depending on blocker evidence.
