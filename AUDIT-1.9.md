# Arus 1.9 · Native mesh quality isolation

## What failed in 1.8
The native per-cell histogram and surface/slice coloring were available, but a user could not isolate the problematic cells by a chosen threshold. An acceptance test against an independently extracted 1.8 installation obtained a normal visualization instead of a selection (KeyError: selection). This was reproduced with an actual FoehnCraft mesh, not fabricated data.

## Change
- Mesh > Isolasi (viewport toolbar or controls) supports inclusive ≥ and ≤ thresholds for native per-cell non-orthogonality, skewness, aspect ratio, volume ratio, volume and closure.
- Select exact owned cell indices with NumPy, excluding and counting nonfinite values. VTK extracts the matching volume cells *before* surface extraction or slicing. The original domain bounding box and full-grid color extent are retained; display sampling is not used for cell counts.
- A numeric threshold, operator and exact whole-volume matched/total count and percentage are displayed. Zero matches and a slice that misses the cells are separately explained. Reset restores the unfiltered mesh. Missing data and invalid requests are rejected; the filter is read-only and resets on a full state refresh.
- MCP tool `mesh_quality_count` returns counts with the same native array/filter contract and revision guard. Tool set now has 20 entries. No new runtime dependencies.

## Actual benchmark
Clean Linux cloud installation with the pinned FoehnCraft 2.3.0 executable, CADQuery/Gmsh and MCP. Dependency check passed. On an 8×8×8 graded hexahedral channel, 512 cells: median cell-volume threshold 0.0008872112154863555 m³ isolates 256 cells. GUI example mean threshold 0.0009765625 m³ isolates 320 cells (62.5%). Counts verified against actual NumPy cell arrays. Whole-grid bounds and color limits preserved. Exact inclusive ties and nonfinite handling independently tested. Source case hash and native grid identity unchanged.

## Simulated user feedback, not human study
- Novice: threshold must be an actual number, and zero matches must explain what to do next. Actual browser test confirms disabled apply with reason and empty-selection message.
- Visual learner: isolate the cells rather than a table count; retained domain box and native colored geometry confirmed in screenshot.
- CFD practitioner: report the whole-volume count, original color scale, and support slicing/reset. Actual native and browser tests cover counts, physical slice location and reset. The user must choose case-appropriate quality criteria; example threshold is not an engineering certification.

## Boundaries
The filter does not remediate or delete mesh cells; it is visual inspection only. The native report may define some quantities per face while isolation uses per-cell arrays. Existing 250,000 owned-cell viewer cap, partition identity and supported cell topology limits still apply. No solver modification, no general mesh optimizer or prism layers. Linux real install and UI/solver tests are not proof of Windows runtime operation; Windows source updater is integrity-checked and tested in a filesystem fixture only.

Private preview; no GitHub publication or merge.

## Release gate
79/79 full server/native regression tests passed (including actual MCP stdio bridge and native isolation); the additional inclusive-tie/nonfinite unit test passed in the separately rerun two-test quality selection suite, bringing the distinct tests passed to 80. All 20 scripted fictitious persona flows passed on clean-installed cloud. Final actual browser isolation test and previous 1.8 mesh region browser regression both passed. Two updater tests rerun separately, with complete payload manifest and all seven supported baseline fixture installations checked. No physical Windows execution.
