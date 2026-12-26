# Arus Suite: optional local MCP preview

This source preview adds a separate stdio MCP bridge to the running Arus Workbench. It is not a new CFD solver and does not add a remote web server. Commands are forwarded through the existing engine's loopback-only API, with explicit workspace selection, instance identity check, session token, and optimistic revision checks for writes. No generic shell, arbitrary file access, raw TOML mutation or configurable external URL is exposed. The bridge cannot distinguish a trusted MCP client from another local process with access to the same workspace; treat your local account as the security boundary. Do not expose Arus to the network.

## Source package (Windows)

1. Extract this preview to a new folder. Do not overwrite your existing installation or project data.
2. Run `Setup-Arus.bat` for the core runtime and `Setup-Arus-CAD.bat` for the optional CAD kernel and Gmsh; read BACA-DULU. Launch the preview through `Launch-Arus.bat`. The default source workspace is the extracted folder's `projects`.
3. From that folder, open PowerShell and install the separate optional MCP SDK:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
   ```
4. Register the absolute paths in Codex or another MCP client. For Codex CLI:
   ```powershell
   codex mcp add arus -- "$PWD\.venv\Scripts\python.exe" -m arus.mcp_server --data "$PWD\projects"
   ```
   Run the MCP server with the repository as its working directory (or configure `PYTHONPATH` to that absolute repository path). In a client TOML configuration, set `cwd` explicitly:
   ```toml
   [mcp_servers.arus]
   command = "C:/path/to/Arus-Suite/.venv/Scripts/python.exe"
   args = ["-m", "arus.mcp_server", "--data", "C:/path/to/Arus-Suite/projects"]
   cwd = "C:/path/to/Arus-Suite"
   ```
   If connecting to an already installed desktop engine, its workspace defaults to `%LOCALAPPDATA%\Arus Suite Data\projects`, but the new preview's plane and mesh UI changes require the updated source engine. Avoid mixing versions; the MCP bridge does not install or upgrade the desktop EXE.

Linux: `sh setup.sh --complete` installs core, CAD/Gmsh and MCP in a single isolated setup. Launch with `./launch.sh`; register the same module and explicit workspace with absolute paths.

## Supported operations (36)

- `project_state`, `create_project`, `open_project`, `duplicate_project`
- `configure_generated_mesh`, `build_sketch_extrusion`, `build_curve_extrusion`, `build_slot_or_ellipse`, `build_rectangular_loft`, `apply_position_feature`, `rebuild_parametric_model`, `generate_cad_mesh`, `mesh_histogram`, `mesh_quality_count`, `cad_planar_faces`, `extrude_on_face`, `solution_audit`, `compare_mesh_candidates`, `apply_recommended_mesh`, `steam_properties`, `steam_saturation_table`, `native_engine_inventory`, `native_diagnostic_codes`, `resolve_active_case`, `estimate_active_case`, `list_face_sketch_drafts`, `save_face_sketch_draft`, `restore_face_sketch_draft`, `discard_face_sketch_draft`
- `set_constant_fluid`, `set_boundary`, `set_solver`
- `start_run`, `run_status`, `stop_run`

Workflow: get project_state → use its revision_token for one edit → read the new state → generate preview mesh → wait for done → inspect the actual quality report → start native flow → wait and inspect convergence and conservation. If the project changes in another module, read again and review rather than resubmit blindly. Asynchronous acceptance is not a completed run. All module windows share the same selected project; duplicate first if you want to keep inputs unchanged. No claim of arbitrary Fusion-style CAD, whole solver command coverage or real-world engineering validation.

For the complete offline Windows bundle, Python and MCP are already installed. Use the absolute `runtime/python.exe` in the extracted package with `--data "%LOCALAPPDATA%/Arus Suite 1.2 Preview Data/projects"` (replace the environment variable with its real absolute path in client TOML). No pip step is necessary. Linux real stdio + native solver integration tested; full Windows physical validation still needs to run the bundled offline preflight.

### CAD volumetric local sizing (1.8)

`generate_cad_mesh` also accepts optional `local_box_bounds_mm` (six global CAD coordinates in mm, xmin,xmax,ymin,ymax,zmin,zmax), `local_box_ratio` (0.25–<1) and `local_box_transition_mm` (0–1000). Bounds must overlap the CAD bounding box. Gmsh combines the Box and optional face group field with the minimum size. Existing revision guard, native mesh count limit, face assignments and physics preservation apply. CAD metadata reports centroid-based inside/outside counts and mean volumes; this is isotropic tetra refinement, not a layered prism mesh.


### Native quality threshold (1.9)

`mesh_quality_count(field, operator, threshold, revision)` returns exact counts of matching owned cells in the current native inspection grid, finite threshold inclusive (`ge` / `le`), plus total cells and count of excluded nonfinite values. It does not mutate the case. In Mesh > Isolate, the same criterion selects real volume cells before VTK surface extraction or slicing; the original domain bounds and full-grid color extent are retained. Counts are whole-volume counts, not visible triangle counts. Empty selections and nonintersecting slices are distinct. Threshold examples are not universal mesh acceptance criteria.


### Face-based sketch extrusion (2.0 preview)

Use `cad_planar_faces(revision)` to read actual native OCC face IDs, centroid, normal and U/V axes for a valid single STEP solid. These face IDs are revision-bound, not mesh boundary group IDs. Select a planar face and pass its returned hash and ID to `extrude_on_face` with mode `join` (outward) or `cut` (inward). Profile in local mm is either `{"shape":"extrude","points":[[-10,-15],[10,-15],[10,15],[-10,15]],"height":20}` or `{"shape":"circle_extrude","cx":0,"cy":0,"radius":10,"height":20}`. Exact OCC footprint common-area check requires the region to lie on the face. Curved faces, inner holes, multiple solids, sketch replay across topology changes and parametric feature-history replay of this face-dependent operation are unsupported. Previous revision remains intact; regenerate mesh and explicitly map boundaries for new topology.


### Native solver audit (2.1)

`solution_audit(revision)` reads the last solve of the active completed or diagnostic run, not a new computation. It preserves explicit native mass rate (kg/s) separately from native relative fractions, the aggregate metric and largest reported relative, boundary flow, conservation ledger, and remediation record (counts, max skewness, threshold, actual native scheme changes). Unsupported/unreported values remain null. The aggregate is not assumed to have a unit if it cannot be associated with the native relative metric. Native convergence and exit status are reported separately; neither is a physical validation assertion. Old revisions are rejected.


### Bounded CAD mesh candidate comparison (2.2)

`generate_cad_mesh` additionally accepts optimizer `standard`, `relocate` (Gmsh Relocate3D three iterations) or `netgen` (Gmsh Netgen three iterations). The original standard default is unchanged. `compare_mesh_candidates(revision,budget?)` evaluates three bounded candidates with the same STEP, target size, boundary assignments and local refinements; read `run_status.study` until done. Native quality report is used; candidates with worse selected max/mean metrics, bad-face counts, invalid geometry, area/volume error increase beyond thresholds or excessive cell cost are excluded. This is not proof of mesh independence or flow validity. No automatic mutation. `apply_recommended_mesh(study_id,candidate_id,revision)` explicitly installs only the recommended exact checked mesh and preview, as a new revision with original case text; stale/tampered candidate rejected and prior results preserved. Rerun the flow calculation after applying.


### Native IF97 steam properties (2.3)

`steam_properties(revision, pressure_pa?, temperature_k?, enthalpy_j_kg?, entropy_j_kg_k?, quality?)` uses the engine's `steam` command. Exactly one of p,T; p,h; p,s; p,x; T,x; p alone or T alone. Pressure absolute, temperature K, specific enthalpy J/kg, entropy J/(kg K), quality 0–1. Returns original native SI output, phase, region, transport values, mixture models when supplied, warnings for near-saturation p,T and nonphysical single-phase native x indicators. Missing properties null, not 0. `steam_saturation_table(revision,axis,start,end,count,spacing)` reads 2–24 native points, linear or pressure-log spacing, absolute Pa or K. Both read-only and revision-guarded; not automatic CFD material setup/phase-change modeling. Native IF97 contract and IAPWS reference checks in AUDIT-2.3.

Native inspector (2.5): `native_engine_inventory()` returns exact native system.info and system.backends inventory (compiled/advertised, not a hardware test). `native_diagnostic_codes()` reads the original registry and usual severity. `resolve_active_case(revision, threads?, max_iterations?)` calls native case.resolve for the selected active project only; optional bounded integer previews 1–64 and 1–1000000 respectively. No generic native tool id, raw set, file path, output path or backend selection accepted. Returns original native envelope including native errors, source SHA-256 and value display comparison. No write to case, no mesh/solver check or run. Requires current revision and idle project. Private native write root, project-only read root, journal environment suppressed.

Resource preview (2.6): `estimate_active_case(revision, threads?, max_iterations?)` returns native case.estimate with bounded resolved topology and current revision, source and imported mesh SHA, host/device memory in bytes, output groups and sizes, steps versus steady upper bound, optional native wall time/hour cost, and OS capacity at preview. No run or project mutation. Generated hex/tet, simple annulus, ASCII project-local Gmsh 2.2/4.1 only, conservative 250,000-cell ceiling; no arbitrary overrides, restart or polyhedral conversion. Wall time remains null when native has no relevant benchmark.

Face draft recovery (2.7): list per-project draft metadata including stale revisions; save open/closed UV geometry bound to active native STEP SHA and planar OCC ID/frame (optional expected_version null only for empty slot, otherwise exact prior version). Restore for matching original geometry only; explicitly discard by version. A draft is not a CAD feature, footprint or replay. No arbitrary read/write paths or client plane axes.

Native result pages (2.8): native_result_page(revision) lists original series; use source_sha256, series, native cursor, limit 1–200 and observed record types. Selected matching completed or diagnostic flow only. No path input.
