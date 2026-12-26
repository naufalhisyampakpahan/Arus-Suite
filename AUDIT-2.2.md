# Arus 2.2 · Bounded native mesh candidate preview

## Gap reproduced
2.1 reported native skewed-face warnings and scheme remediation, but could not test candidate meshing strategies without manually regenerating the active mesh. Acceptance test failed in independently extracted 2.1 because the comparison and quality gate did not exist. No solver change was needed.

## Workflow
- In Mesh, choose **KANDIDAT / Compare mesh candidates** on an already-generated CAD mesh with saved controls and native inspection. Compare three sequential candidates on the identical STEP, target size, original face assignment and local sizing (face and box). Gmsh HXT/Delaunay with standard optimization, Relocate3D (3 iterations), or Netgen (3 iterations) is supported. Standard remains the existing default; the comparison chooses three distinct alternatives to current algorithm/optimizer.
- Active mesh, case, and completed result remain unchanged during candidate generation. Candidate ownership is a local study; bounded cell budget 1,000–250,000 (must cover source mesh), conservative disk headroom guard, actual native cell and report validation, cancellable study. Failed candidates stay visibly rejected; one failed candidate does not make the others acceptable by default.
- Same native quality metrics for baseline and each candidate: max/mean skewness, count above 0.9, max/mean nonorthogonality, count above 70°, cell count. The **non-worse gate** requires positive volume, no negative volumes/inverted faces, each boundary area within 0.5% and same names, CAD relative volume error increase ≤1e-6, actual budget and count-cost guard (≤125% or +32 cells, whichever is greater). All six quality metrics must be no worse within numerical tolerance, and at least one must strictly improve. A smaller skew maximum alone does not qualify. Candidate chosen by lowest total threshold exceedance, max skew, max nonorth, mean skew, mean nonorth, cell count. If no eligible candidate, Apply is locked.
- Explicit **Terapkan mesh terbaik** installs the exact verified candidate artifacts, not a regenerated mesh. Native report, preview, STEP and mesh hashes verified. A new immutable CAD revision and native mesh run are created; original TOML bytes, boundaries, old mesh and old flow history preserved. Active result invalidated because new mesh needs a fresh solve. Stale and tampered results are rejected.
- CSV exports candidate metrics and reasons. MCP `compare_mesh_candidates` and `apply_recommended_mesh` now total 25 tools. Existing `generate_cad_mesh` accepts explicit optimizer. No FoehnCraft solver modification.

## Native benchmark (actual repeatable 2.0/2.1 civilian protruding channel)
Fixed STEP volume 412 cm³; target size 12 mm, same face assignments.

| Method | Cells | Max skewness | Mean skewness | Faces skew >0.9 | Max non-orth (°) | Mean non-orth (°) | Eligible |
|---|---:|---:|---:|---:|---:|---:|---|
| HXT standard (active) | 1673 | 1.142684 | 0.208771 | 2 | 56.008662 | 21.094751 | baseline |
| Delaunay standard | 1648 | 1.129166 | 0.212136 | 13 | 59.313600 | 20.861882 | rejected |
| HXT + Netgen | 1577 | 0.686912 | 0.179449 | 0 | 50.721159 | 18.657026 | yes |
| Delaunay + Netgen | 1555 | 0.521953 | 0.177049 | 0 | 48.853616 | 18.252598 | recommended |

All four had zero negative volume/inverted faces, zero nonorth above 70°, same boundary types and areas and CAD volume to numerical precision. Recommended mesh lowered maximum skewness by ~54.3% with 118 fewer cells (~7.1%); native flow converged after 54 iterations vs previous 55 and no native automatic scheme-change record entries. The result is evidence for this case, not a guarantee for all geometries or physical validation. Both old and new solved revisions were reopened successfully. No automatic model changes before explicit Apply. Actual UI shows rejection reason, candidate ranking, budget error, CSV and exact applied candidate.

## Persona cases
Novice gets concrete result and explanation instead of magic optimize; actual UI keeps Apply disabled until candidate passes. Visual/practical user sees comparative maxima and counts, including rejected standard Delaunay despite lower skew maximum. Cautious engineer tests tampering, stale study, budget guard and restoration of both flow runs. These are fictional scripted persona cases, not human interview claims.

## Limits
Not a universal mesh optimizer, no guarantee of mesh independence, CFD convergence or physical validity. Quality gate is conservative and restricted to supported single STEP fluid domains with committed mappings and localized refinement controls; no external case dependencies, restart, mixed or polyhedral mesh. Gmsh Netgen/Relocate3D actual availability verified in clean cloud. Native reports may use face-based definitions rather than cell-based metrics. Native Windows physical runtime not verified. No new runtime dependency, private update, no GitHub publication.

## Release gate
89/89 full native/server regressions passed, including native candidate study and 25-tool MCP stdio. Final targeted candidate tests separately passed (2/2), including tamper and restore both actual solved revisions; MCP retest 2/2. Final real browser comparison, budget, CSV and exact gated apply passed; 1.8 mesh-region GUI regression passed. All 20 scripted fictional persona flows passed. Updater 2/2 separately, full checksum manifest and ten prior-version fixture installs verified. Clean Linux cloud installed and dependency check passed. Physical Windows execution not verified.
