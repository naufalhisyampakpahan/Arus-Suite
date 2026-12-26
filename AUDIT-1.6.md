# Arus 1.6 — direct hole handles and endpoint snapping (26 Dec 04:30 WIB)

## Recovery and installation
The previous cloud workspace was reset. Restored the private 1.5 source archive from Library and executed `sh setup.sh --complete` on a fresh Linux cloud environment. Official pinned FoehnCraft 2.3.0 reported linux-x86_64, HDF5/metis, CPU backends; CadQuery 2.7.0 and Gmsh 5.0.0 imported, MCP SDK and pip check passed. Test-only Playwright and official Chrome for Testing headless shell were installed separately. No Windows physical test.

## Acceptance and reproduction
- Baseline 1.5: drawing a rectangular profile with two holes succeeds; dragging the first hole centre does not alter the selected hole. The new ordinary-mouse GUI test failed as expected (X stayed 0 instead of -30 mm).
- 1.6: orange centre/radius handles on closed sketch, numerical fields reflect actual pointer edits. Direct move and size with grid snap, selection and dimensions. Invalid overlap/outside/too-small preview draws red and disables extrusion; release restores the prior valid geometry and shows a cancellation reason. Pointer cancellation restores draft.
- Bounded undo/redo (100 edits) for sketch geometry; Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z, keeping numeric text editing standard. New edits invalidate redo. The capability is sketch editing, not a general constraint solver or full application history.
- Open polygon close snap uses raw screen hit to start point, independent of current grid; preview hint and crosshair snap to actual start. This prevents a broken closure after changing grid spacing.
- Native OCC check: 120×80 mm rectangle with radii 15 and 10 mm at height 30 mm -> exact net volume `(9600-325π)*30 mm³ ≈ 257.37 cm³`. The second test closes a triangle at its off-grid start after grid changes, native volume 36 cm³. First triangle test observed the old model during asynchronous completion; wait for new parameter identity, then analytic volume passed.
- Previous CAD curve, Bézier, arc, ellipse, slot and rectangular dimension locks were retested through GUI and native OCC. Compact updater accepts 1.2 through 1.5, preserving projects and previous application files; tests simulate filesystem operation on Linux.

## Persona critiques (fictional perspectives grounded in tests)
- P04 visual learner / CAD operator: before, editing a hole meant selecting the list and typing numbers; actual centre and radius drag now pass. Remaining gap: layer/tool selection and nonconcentric profile editing.
- P05 boundary-case explorer: dragged hole into the second hole; build disabled during intersection, release restored valid model with visible warning. Remaining gap: general trim/coincident/tangent constraint and polygon self-intersection highlight.
- P07 precision designer: undo/redo and grid-independent closure pass; OCC geometry volume remains analytic. Remaining gap: constraint graph/DOF, exact tangent and face-derived workplanes.

## Evidence
- Full native/regression 75/75; final 1.6 updater variants 2/2 retested separately on Linux.
- Targeted browser test: direct two-hole handles, radius change, overlap rollback, keyboard history, native volume, grid-independent snap.
- Previous curve/ribbon GUI workflow passed.
- No new solver tools are claimed; 1.5 catalogue remains an honest audit. Next work: constraint/DOF, face-based workplane, complex drawing and mesh controls.

- All 20 baseline persona scenarios were run on the fresh installed Linux environment: **20/20 passed**, see QA-1.6.json. Simulated perspectives, not human user testing.
