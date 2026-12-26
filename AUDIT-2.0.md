# Arus 2.0 face development preview (not completion of Masterplan 2.0)

## Gap reproduced
1.9 could draw on XY, YZ and XZ with offset, but it could not use the actual selected face of an existing solid. In a separately extracted 1.9 installation, both new acceptance tests failed due to the missing native face catalogue / face extrusion contract.

## Implemented workflow
1. Open Arus CAD, create or import a valid single STEP solid, click **Sketsa muka**.
2. Click a real OCC face in the 3D viewport or select it from the list. Curved faces are labelled and cannot enter the sketch editor.
3. Sketch a polygon, rectangle or circle in the local planar U/V frame. Origin = native face centroid, outward normal = native face normal, U = deterministic projection of a global basis, V = N × U. Projected native boundary is drawn as a dashed reference on the canvas; grid snap, drag, precision edits and H/V constraints remain available.
4. Select Join outward (+ normal) or Cut inward (− normal), set depth 10–1000 mm, and extrude. Worker independently recomputes the frame from the exact selected source STEP. Exact OCC common area between the resulting footprint and selected face must equal full profile area; profiles outside the face or in an existing hole are rejected. Solid generation requires valid, single connected positive volume. Previous revision remains intact on error and success. New topology needs explicit boundary assignment and remesh.
5. Two new MCP tools: `cad_planar_faces` read actual face frames and `extrude_on_face` perform scoped join/cut. Exact STEP SHA-256 and revision guards reject stale selections. OCC face IDs are distinct from Gmsh boundary group IDs.

## Verification
- Actual clean cloud install, pinned FoehnCraft 2.3.0, CadQuery/Gmsh/MCP; dependency check clean.
- Box 100×80×50 mm: initial 400 cm³. 20×30 mm rectangle ×20 mm extrusion adds 12 cm³ = 412 cm³. Same footprint cut removes 12 cm³ = 388 cm³. Actual native OCC result, positive volume and history checked.
- Arbitrarily rotated box (33° around Y), 10 mm radius circle ×20 mm, join volume increase exactly 2000π mm³ within 1e-5 mm³. Negative-facing annular face: circle in central hole rejected; valid cut on bottom face removes 250π mm³. Curved face rejected, stale SHA rejected.
- Browser/Playwright: direct 3D top-face click, real mouse rectangle on UV plane with boundary shown, exact native join/cut, out-of-face failure keeps editor and original revision, successful retry, curved-face rejection. Prior polygon H/V and curved sketch editor regressions passed.
- Fictional persona feedback anchored in actual UI: visual beginner can select by mouse or list, then see the original outline; precise user can draw/dimension on a local plane and choose depth; cautious user gets a clear out-of-face explanation and retained model. No claim of human user study.
- This is not general Fusion parity: the workplane sketch draft is temporary until applied; no inner loops in face extrusion, no curved surface sketching, no multi-solid assembly, no face-dependent replay across changing topology. New face operation marks history non-replayable; old immutable revisions can be selected safely. Native solver is unchanged. Physical Windows runtime remains untested; source-only updater fixture tests do not establish Windows execution.

## End-to-end CFD integration
Joined box was explicitly assigned inlet/outlet/wall and native tetra meshed (1,673 cells, 412 cm³, zero negative volumes and inverted faces). FoehnCraft flow converged at iteration 55; reported relative mass imbalance 1.47e-9. Native result slice rendered real speed data. The solver reported 2 skewed faces / 4 poor cells, max skewness 1.143, and automatically switched pressure-gradient and face-velocity schemes. This is a reason to improve mesh/solver diagnostics, **not** a claim of ideal mesh quality or physical validation.

## Release gate
82/82 full native/server regression tests passed, including actual 22-tool MCP stdio workflow. Additional annular/negative-normal and CAD→Mesh→Flow→Post tests were executed with the final four-test focused face suite (4/4); 84 distinct regression tests passed in total. 20/20 scripted fictional personas passed. Final real browser face workflow, and existing H/V and curve UI regressions passed. Two updater tests passed separately; complete checksum manifest and install fixture for all 8 supported prior versions verified. No changes published.
