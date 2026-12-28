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

### STEP edge operations (2.9)
`cad_edge_catalogue(revision)` returns the current native OCC edge IDs, type, center and length in mm, plus the exact `edge_hash` of the STEP file. Bounded to 200 edges and no arbitrary paths. `status=unavailable_or_limit` means no usable catalogue; do not guess IDs. `apply_edge_feature(operation, edge_ids, amount_mm, edge_hash, revision)` accepts fillet or chamfer, 1–50 distinct IDs and radius/distance 0.1–100 mm. Exact hash is mandatory; stale revision/hash is rejected. Read `run_status` for asynchronous native kernel result. On failure prior solid is preserved; kernel may reject geometrically impossible combinations. Successful features invalidate the old mesh and require reassigned boundaries.

### Multi-region mesh (2.10)
`generate_cad_mesh` accepts `local_boxes` containing 1–3 objects with `bounds_mm`, `ratio`, `transition_mm`; do not mix with legacy `local_box_bounds_mm`. Existing single-box clients remain supported. Native Gmsh combines boxes and optional boundary-group refinement via Min field. `mesh_regions_stats` records per-region, unique union and overlap centroid counts; overlapping per-region counts are not additive. The whole-volume finest-size conservative estimate and actual maximum cell budget still apply. Candidate comparisons retain every box.

### Native derived fields (2.11)
`derive_native_fields(fields, revision)` supports the five actual `post.derive` field families: vorticity, q-criterion, lambda2, enstrophy, strain-rate. Selected matching steady run with `restart.h5`, loaded grid ≤100,000 cells, restart ≤64 MiB and ≥256 MiB measured available RAM. Source case/restart/manifest fingerprinted; temporary native result must match original point order, cell connectivity, type, counts and finite field values. Returns native cell extrema, iteration, run/source hash and session key. No arbitrary source path, overrides, write into original run or recomputation of solver. Derived grid is session-only, invalidated by new run/case or changed source. The Post UI supports derived slice/surface, native containing-cell probe and provenance CSV. Diagnostic run is explicitly labeled; transient derivation is deliberately unsupported in this preview.

### Rounded pipe sweep (2.12)
`build_pipe_sweep(points_mm, diameter_mm, bend_radius_mm, revision, plane, offset_mm)` builds one exact circular fluid solid along 2–16 open planar points. Centreline bends are constant-radius tangent circular arcs, with native wire length and swept volume validation. Path self-crossing, inadequate nonadjacent clearance, near U-turns, overlapping tangent lengths and invalid sizes rejected; native OCC verifies geometry and volume. Native imported STEP end faces are suggested as inlet/outlet only if exact planar cap centre and area signatures match, then user must confirm fluid domain before meshing. No fabricated geometry, not a general 3D assembly or wall-thickness model.

`save_pipe_sweep_draft` stores 0–16 finite draft points (including incomplete geometry) and dimensions separately from the ordinary sketch. Read `project_state.sweep_draft.record.version`; pass exact expected version, or null only for a new draft. Conflicting writes are rejected; no geometry revision is modified.

### Optional pipe wall (2.13)
`build_pipe_sweep` and `save_pipe_sweep_draft` accept optional `wall_thickness_mm` (0–20). Outer diameter ≤300 mm and centreline radius strictly above the outer radius; nonadjacent clearance uses outer diameter. Native OCC outer-minus-inner solid independently validated; exported wall STEP/STL is separate from fluid geometry and never used as CFD mesh. Fluid cap assignment/confirmation remains mandatory. New fluid features invalidate the previous wall; prior revision remains in history. This is not conjugate heat-transfer setup.

### Lightweight CAD discovery (2.14)
`project_state.cad_available` indicates optional packages detected in the chosen worker Python, not proof of successful native loading. `cad_readiness` distinguishes missing, detected, partial, verified and explicit dependency failure, including separate actual CAD/mesh verification. Startup no longer imports heavy optional packages. The setup/offline installer still actually validates CadQuery/Gmsh. The first real operation is the native verification, and explicit loader failures disable CAD with a clear diagnostic. New CAD operations are rejected below 256 MiB measured available RAM; below 800 MiB the UI warns, not a performance guarantee.

### Multi-station ruled loft (2.15)
`build_station_loft(profile_type, stations, revision, plane)` builds 2–8 same-type parallel stations (`circle` or `rectangle`), each with `z_mm`, `cx_mm`, `cy_mm` and `radius_mm` or `width_mm`/`depth_mm`. Axial coordinates increase ≥1 mm, bounded profiles and exact analytic sectional integral. Native OCC makes one valid ruled solid; suggests inlet/outlet cap mapping only when actual native plane location and area match. User confirmation before native CFD. `save_station_loft_draft` stores independent editable incomplete station drafts with optimistic version from `project_state.loft_draft`; no geometry change. Not a mixed-profile or smooth NURBS loft.

### Selected-face refinement (2.16)
`cad_mesh_face_catalogue(revision)` returns the active STEP `geometry_hash` and actual Gmsh surface tags, group, area and centres for mapped STEP (up to 500 faces). These are **not** OCC sketch/workplane face IDs. `generate_cad_mesh` accepts `local_faces={geometry_hash,face_ids,ratio,distance_mm}` (1–16 distinct actual IDs, ratio .25–<1, distance 1–1000 mm). Native Gmsh Distance/Threshold combines with boundary-group and region-box sizing via Min field. Exact STEP identity/face signatures, conservative cell-budget preflight and actual cell budget apply. Native triangle areas report selected and other faces in m², not a physics accuracy claim. Candidate comparisons preserve the face rule; clearing it removes prior stats.

### Native datum planes (2.17)
`native_datum_planes(planes, revision)` accepts 1–4 axis-aligned plane objects (`axis`: x/y/z, `position`: .01–.99 of native bounds, `direction`: ±1, `snap`: cut/faces). Scope matching selected loaded steady run, actual restart, same caps as native derived (≤100k cells, 64 MiB restart, ≥256 MiB RAM). Native `case.resolve` gives exact active configuration; temporary resolved TOML contains only requested datum definitions; actual `post.datums` returns signed mass/volume/momentum flux, area, native area means and exact flag. `faces` can move the requested plane to closest faces; snapped coordinate is not returned, so UI labels requested coordinate. No source run/case writes, no arbitrary native endpoint, provenance CSV revalidates source. Diagnostic runs explicitly marked; transient and other datum geometry types not supported in this preview.

### Native legacy case migration (2.18)
`native_case_migration(revision, mode="preview")` runs actual native `case.upgrade` on a bounded temporary copy of the active project TOML. Returns source and target formats, native notes, semantic/line diff, exact SHA-256s and idempotent format check. If explicitly authorized by the user, call mode="apply" with both case_sha256 and candidate_sha256 from the preview. It recreates the same bytes, validates project-relative assets and native resolver, creates a sibling TOML revision and activates it. Original case, mesh and run history remain untouched; old results are invalidated for new revision. Future format refused with native reason. Format check and resolver are not a solver or mesh precheck.

### Mixed station loft (2.19)
Existing `build_station_loft` and `save_station_loft_draft` accept global `profile_type="mixed"` with each station carrying its own `profile_type` circle/rectangle and matching dimensions. Exact ruled transitions between circles and rectangles (four aligned quarter arcs and four rectangle edges) with analytic mixed sectional integral and kernel volume comparison. Same-type inputs from 2.15 remain compatible. Cap mapping based on actual STEP areas/centres, explicit fluid confirmation. Mixed mode supports parallel profiles only, no twist or smooth loft.

### Native numerical expression preview (2.20)
`preview_native_expression(source, allowed, constants, points, revision)` calls actual native `expression.eval`, up to 512 character math syntax, nesting 32, subset xyzt, at most 16 finite named numeric constants ±1e12, 1–128 explicit [x,y,z,t] points ±1e9. Native compiler errors retain diagnostic code/message. Undefined/nonfinite samples are null and never converted to zero; returned extrema use only finite samples. No raw environment, table files, arbitrary paths, case mutation or solve. UI plots a chosen axis with coordinate/time labels and discontinuity gaps, exports CSV/JSON. Preview is not proof of physical validity across the domain.

### Native D77 schema reference (2.21)
`native_case_schema(revision, mode="inventory")` returns actual original FoehnCraft case.schema section/definition/index counts, native schema digest and group names. Search mode with matching schema_sha256, scope, group, query (≤120 chars), offset and limit 1–40 returns bounded exact node summaries, native units/defaults/runtime flags where present. Detail mode uses an indexed local JSON pointer only, returns exact native schema fragment and child/reference links. UI can download original full schema result. No arbitrary filesystem path or external references. Native 2.3.0 has 50 sections, 283 definitions, 2758 indexed nodes. This reference does not prove all GUI editors or physics combinations are supported.

### Elliptic station loft (2.22)
`build_station_loft` and `save_station_loft_draft` additionally support profile_type="ellipse", with radius_u_mm/radius_v_mm (semi-axes 3–500 mm); mixed station own profile_type can be circle, ellipse, or rectangle. Explicit ordered quarter-arc correspondence, with OCC automatic matching disabled only for ellipse-containing lofts; actual kernel validity and analytical integral required. No arbitrary twist. Existing circle/rectangle/mixed inputs remain compatible.

### Native dataset HDF5 export (2.23)
`export_native_dataset(fields, revision, fidelity=None)` calls original FoehnCraft post.dataset on current accepted converged steady single-block fields.vtkhdf, ≤100000 cells, ≤64 MiB input/output, ≥256 MiB measured available RAM, ≥128 MiB free export disk; 1–8 actual fields from project_state.native_dataset and optional manual fidelity integer 0–100. Validates exact field arrays, graph and boundary dimensions/indices, counts, provenance and source hashes. New file created in project exports/ only, relative_file and SHA-256 returned; UI download ticket scoped to revision and source. Native HDF5 includes local source/result paths, so review before sharing. Not physical validation or support for transient/multi-block/derived datasets.

### Multiple polygon inner profiles (2.24)
`build_sketch_extrusion` accepts `polygon_holes` (up to eight simple closed loops, 3–20 vertices each, ≤100 total vertices) in addition to circular holes. Strict containment in outer polygon or circle, segment intersection/touch/nesting and circle overlap checks; native OCC Boolean and analytical volume equality. Interactive sketch supports click-to-close, pending draft recovery, vertex drag/numeric editing and undo/redo. General face sketch still excludes inner holes.

### Native Poisson pressure-solver laboratory (2.25)
`run_native_poisson_benchmark(revision, preset, solvers, backends, threads, repeat, max_iteration_ratio)` runs actual original FoehnCraft study.poisson on an isolated manufactured hex unit box. Standard 512/4096/32768 cells (≥512 MiB available RAM); light 64/512/4096 cells (≥256 MiB). CPU/CPU-serial only, amg/amg-double/jacobi, 1–4 threads, 1–3 repetitions, ratio threshold 1–10. Native failed-checks exit2 retained, not a crash or pass. Returns validated native report rows, iteration ratios, actual true residual and measured timings, reference difference, bitwise comparisons and source TOML hash. No user project mutation or claim of industrial validity.

### Sketch hole pattern preview (2.26)
`preview_sketch_hole_pattern(draft, selection, pattern, revision)` validates an ordinary closed polygon/rectangle/circle draft, no pending inner loop. selection=`{kind:"circle"|"polygon",index:zero_based}`. Grid requires 1–4 columns/rows, at least two instances, signed U/V pitches; radial count2–8 with explicit pivot and signed angle step (total span<360°). Returns cloned holes, exact candidate_profile, analytical area and volume, source hash; does not save draft or build geometry. Strict checks against all other circular/polygon holes and outer profile. GUI preview ghost + explicit apply, then existing build_sketch_extrusion or UI extrusion verifies actual native OCC. Draft retains concrete resulting loops; this is not a persistent associative array feature tree.

### Original velocity arrow sampling (2.27)
`sample_velocity_vectors(revision, mode, axis, position, scope, limit, scale, length_mode, frame)` returns actual original native velocity vector components and sampling origins: volume cell centres or actual cut polygons/exterior face centres carrying adjacent cell vectors. Deterministic index sample up to900 (400k candidate cap); zero/nonfinite counts explicit. Display length is separate relative-to-speed or uniform direction-only scaling, not physical trajectory. Actual saved transient frame optional, diagnostic result labelled, no derived field mixing or mutation. UI single-buffer arrow overlay and CSV.

### Exact 2D corner features (2.28)
`preview_sketch_corners(points_mm,corner_features,revision)` returns exact tangent line/arc geometry with independent Green area/perimeter and segment intersection checks. Each feature zero-based vertex, kind fillet/chamfer, size_mm 0.5–500 (fillet radius, equal chamfer setback), up to12 corners. Adjacent tangency clearance and nonadjacent exact line/arc intersections checked. `build_sketch_extrusion` accepts corner_features as alternative to inner holes, builds actual OCC face and solid with exact area/volume comparison. Ordinary polygon/rectangle only, no inner holes/face sketch/revolve with corner features.

### Exact steady-run scalar comparison (2.29)
Use project_state or run_status for current run ID and project_state.comparison for prospective matching run IDs and allowed fields. Call compare_flow_runs(baseline_run_id, field, revision). Requires converged accepted steady results, exact native mesh and cell order, finite scalar fields, matched pressure convention, one block and bounded resources. CSV from GUI or MCP statistics; delta displayed in Post; no arbitrary interpolation, no source edits.

### Exact rigid CAD transforms (2.30)
apply_position_feature operation translate with parameters {"offset_mm":[x,y,z]}, or rotate with {"axis_vector":[x,y,z],"pivot_mm":[x,y,z],"angle_deg":90}. World mm, right-hand signed degrees, nonzero axis and angle; native OCC verifies centroid, area and volume. Transforms wall with fluid when present; new immutable STEP and replayable timeline, boundary assignment must be reconfirmed.

### Exact sketch profile offset (2.31)
preview_sketch_offset(draft, distance_mm, mode, revision) returns read-only candidate extrusion profile and analytic net area. Modes replace (positive outward or negative inward) and inner_loop (negative only). Strict geometric containment, miter and clearance checks; no automatic topology repair, rounded outlines excluded. Existing constraints and locks prevent outline replacement but stay preserved when creating an inner loop.

### Native STL audit (2.32)
audit_native_surface(variant, revision) where variant original / fluid / wall must exist in project_state.surface_audit. Exact native mesh.surface, original STL units preserved, separate normalized/generated sources use mm. Native report returned as-is; clean false is a completed diagnosis. No mutation or arbitrary paths.

### Native scalar verification lab (2.33)
run_native_scalar_benchmark(revision, preset, problem, schemes, backend, threads, target). Isolated manufactured native study.scalar (diffusion or convection–diffusion), 64→4096 or512→32768 cells, central/upwind, CPU/serial. Native errors and independent observed order. target scheme gives order expectation according to scheme and problem; second_order common target intentionally can fail. Actual failed-checks status preserved, no active case edits.

### Native CPU timing lab (2.34)
run_native_cpu_benchmark(revision,preset,cases,threads,iterations,budget_mib). Direct bench.suite on original pinned MIT v2.3.0 channel/cavity cases. Actual native timing, memory, unranked no_reference and skipped ladder after memory guard. Fixed iterations, not convergence or physical validation; no reference writes or arbitrary input.

### Native shell + cavity (2.35)
Read cad_planar_faces for exact current OCC face_hash and planar face IDs; build_shell_cavity(face_ids, face_hash, thickness_mm, revision). Inward only, 1–6 distinct planar removed faces, leaves at least one wall face. Separate native wall/fluids, zero-overlap partition and opening cap checks; immutable prior revision; explicit new mesh boundary assignment, no automatic CHT.

### Native graded mesh segments (2.36)
preview_mesh_segments(axis,segments,revision,budget), configure_mesh_segments(...), inspect_mesh_segments(axis,revision). Each segment supplies to (m), cells (base), ratio last/first. Empty resets selected axis uniform; one to eight rows cover domain exactly. Other axes and physics unchanged, only regular unperturbed generated hex grids. Inspect after generating a matching native mesh; exact actual coordinates/count plus source SHA.

### Native wall-face audit (2.37)
audit_native_wall(revision) returns wall catalogue and source_sha256. Query with series, metric, exact source hash, optional y+ lower and upper. Original native wall CSV of matching accepted steady result; actual samples, y+ only if native exports it, unweighted stats, centroid projection and no original writes.

### Advanced native geometric datums (2.38)
native_advanced_datums(datums,revision). Supports 1–4 shape dictionaries: plane(point,normal), disc(point,normal,radius), rectangle(point,normal,up,width,height), boundary(boundary), box(lower,upper), cylinder(start,end,radius). Coordinates in metres; normalized directions; native result boundary names; bounded domain. Exact native flag and source hash, nominal measure separately from native integrated/sampled values. No original writes.

### Native CAD mirror (2.39)
mirror_cad_solid(normal,point_mm,mode,revision). Arbitrary plane, Replace or connected Join, old revision unchanged, native geometric invariants; separate wall preserved in Replace, Join blocked if separate wall exists.

### Native circular through-bore pattern (2.40)
circular_hole_pattern(center_mm,axis_vector,radial_vector,pitch_radius_mm,hole_radius_mm,count,sweep_deg,revision). Native all-way cuts on one valid fluid solid, 2–24, exact native per-bore intersection/removal measurement; no arbitrary source files, separate wall blocked and old model preserved.

### Native water-droplet optics (2.41)
native_water_mie(revision,radius_min_um,radius_max_um,points_per_decade,temperature_min_k,temperature_max_k,temperature_step_k). Built-in water only; native Planck-weighted radiation optical table, actual grid and exact original native JSON SHA; temperatures are radiation weighting, not liquid-water temperature. Isolated, no active case changes.

### Native educational spring law (2.42)
native_spring_curve(revision,law,k1_n_m,k2_n_m,preload_n,travel_mm,knee_mm,points). Isolated ideal static spring curves, zero preload for two-linear series/parallel, independent force formula, exact native CSV and authored TOML. No pressure or equipment design.

### Native ideal oscillator (2.43)
native_ideal_oscillator(revision,mass_kg,stiffness_n_m,damping_ratio,amplitude_mm,cycles,samples_per_cycle). Isolated no-contact original native body.run, bounded 1–3 natural periods, analytical displacement/velocity and relative energy check, native ledger, exact CSV and authored TOML. No fluid pressure or actual equipment design.

### Sketch topology (2.44)
preview_sketch_topology(draft,operation,index,revision,fraction). Zero-based closed polygon edge split 0.05–0.95 or vertex remove (fraction null). Compatible constraint remap, source area check and full candidate geometry validation, no persistent edit; save candidate draft or build its validated profile separately.

### Native session lifecycle audit (2.45)
native_session_lifecycle(revision,preset,batch_steps). Fixed isolated original journal.replay, steady or thermal_transient 192-cell example, 1/3/5 advances, all nine session IDs, 16 statuses and 3 expected guard codes. Returns reproducible authored case/script SHA, not returned field arrays or persistent live session.

### Native quality hotspots (2.46)
mesh_quality_hotspots(revision,field,operator,threshold,limit). Exact matching single-block native mesh full-face connected components, inclusive threshold, ≤100k mesh/25k selected, top1–20, source SHA and omitted counts. Bounding boxes/statistics, no mesh changes.

### Named CAD boundary groups (2.47)
assign_cad_boundaries(assignments,revision,fluid_confirmed). Every current mapped Gmsh face ID assigned a role or role_lowercase_slug. At least one inlet/outlet role, explicit confirmation, distinct native names; generate_cad_mesh local_group also accepts assigned valid custom group.

### Advanced boundary mapping (2.48)

`prepare_cad_boundary_mapping(revision, geometry_hash)` opens the native face catalogue on an exact unmapped current solid. Pass current CAD `edge_hash`, then wait for run completion; previous geometry and wall files stay unchanged. Confirm assignments and remesh.
