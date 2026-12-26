# Arus 1.8 — native local volumetric mesh refinement (26 Dec 05:00 WIB)
## Scope and reproduction
User's earlier complaint: mesh controls still limited. The installed 1.7 source had a single face-group refinement, but no way to refine a volumetric subregion independent of faces. The new GUI acceptance test failed against the 1.7 source with the region-control button absent. Same actual Linux installation updated in place to 1.8; dependency pins and FoehnCraft original binary unchanged.

## Implemented
- Mesh toolbar REGION leads directly to a global-coordinate axis-aligned 3D Box (X/Y/Z min/max in mm) with target spacing ratio 0.25–<1 and transition thickness. Native Gmsh Box field (isotropic tetrahedra) combines with the optional existing face group Distance/Threshold using Min. No claim of prism boundary layers.
- Reject reversed/empty/out-of-bounds boxes, nonfinite inputs, invalid ratios/transition and noninteger/out-of-range cell budgets. Server checks region bounds before cloning a new immutable mesh revision; rejected region preserves the old CAD/mesh. Budget estimate intentionally assumes whole volume at smallest spacing (conservative, may reject some feasible local cases); actual generated cell count is checked. Persist max_cells plus region configuration after remesh.
- Exact native centroid classification of first-order tetrahedra, with actual positive cell volumes and counts for inside/outside. Region statistics cleared on later no-region remesh. A zero-centroid region warns rather than pretending success; CAD bounding box overlap does not prove overlap with an irregular fluid domain.
- One-click region Z-midplane volume slice in Mesh shows actual native per-cell geometric volume, not synthetic colour/CFD results. Use other quality fields as usual. CAD-study workflow explicitly keeps independent global grids (no local sizing) and original project remains unchanged.
- Existing MCP generate_cad_mesh extended with optional local_box_bounds_mm, local_box_ratio, local_box_transition_mm; no new arbitrary command tool. Existing stale-revision/face mapping/physics protections remain.

## Native numerical evidence
Box 100 × 80 × 50 mm, global size 12 mm, local box [25,75,20,60,10,40] mm, ratio 0.4 (target 4.8 mm), transition 8 mm, budget 100000:
- Uniform baseline 1,544 tetrahedra; actual regional mesh 3,881 tetrahedra.
- Actual native centroids: 1,832 inside, 2,049 outside; mean cell volumes 3.201703434e-8 and 1.665909190e-7 m³ (inside ~19.2% of outside, or ~80.8% smaller on this example). Not a general exact spacing guarantee; transition region is counted outside.
- Actual native mesh/negative/inverted checks, remesh physics/boundary preservation and compound inlet+region passed; subsequent global mesh removes old local stats. Invalid external region kept original mesh.
- Actual GUI reproduced missing region on baseline, tested reversed bounds blocks Generate with explanation, valid region creates native mesh, configured 100000 budget persists, region view shows measured values and Z 0.025 m volume slice. Screenshot proves real cell field.
- P09 laptop-conscious persona: conservative estimate and hard budget remain, now budget survives successful mesh. P12 mesh engineer: independent local refinement actual, no invented layer or false mesh convergence. P14 data analyst: one-click native volume slice and separate inside/outside numerical evidence. Remaining gaps: direct 3D box dragging, multiple regions, prism boundary layers, robust face plane/assembly, large-mesh LOD and measured Windows performance. The personas are simulated interpretations of actual tests, not interviews.

- Added orange live 3D box outline labelled preview (not mesh boundary), updated on input and hidden for invalid region. Verified actual GUI screenshot and native volume slice through the final build. Persisted budget 100000 after remesh. Dedicated actual stdio MCP call generated a region with 1,801 inside cells and 2,072 outside, with different mesh triangulation than the CAD-box fixture as expected.

## Final test gate
78/78 native/regression tests, 20/20 persona workflows, actual stdio MCP region, 2/2 final updater variant tests and dedicated GUI overlay/slice passed. Region and no-region remesh retest passed. Linux installed environment only; Windows physical still unverified.
