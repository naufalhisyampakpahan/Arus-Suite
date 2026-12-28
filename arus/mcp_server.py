"""Optional local MCP bridge. It never opens a network listener or launches a solver itself."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from mcp.server.fastmcp import FastMCP

MAX_RESPONSE = 25_000_000
Template = Literal["channel", "cavity", "blank", "elbow", "heated-channel",
                   "heated-transient", "poiseuille-verification", "scalar-channel",
                   "species-channel", "buoyant-cavity", "vof-dam-break",
                   "cht-conduction", "cht-channel", "plate-exchanger",
                   "porous-channel", "mrf-couette", "two-fluid-column"]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class LocalArus:
    def __init__(self, workspace: Path):
        self.workspace = workspace.resolve()
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _get(self, url, data=None, headers=None):
        r = Request(url, data=data, headers=headers or {})
        try:
            with self.opener.open(r, timeout=30) as response:
                raw = response.read(MAX_RESPONSE + 1)
                if len(raw) > MAX_RESPONSE:
                    raise RuntimeError("Arus response exceeds bridge limit.")
                return raw
        except HTTPError as exc:
            if exc.code == 409:
                raise RuntimeError("Arus revision changed. Read project_state and review before retrying.") from None
            try:
                detail = json.loads(exc.read(8192)).get("error", "Request rejected")
            except (ValueError, AttributeError):
                detail = "Request rejected"
            raise RuntimeError(f"Arus HTTP {exc.code}: {detail}") from None

    def _identity(self):
        try:
            session = json.loads((self.workspace / ".suite-instance.json").read_text(encoding="utf-8"))
            port, instance = session["port"], session["id"]
        except (OSError, ValueError, KeyError) as exc:
            raise RuntimeError("Open Arus with the specified workspace before using MCP.") from exc
        if type(port) is not int or not 1 <= port <= 65535 or not isinstance(instance, str):
            raise RuntimeError("Invalid local Arus instance manifest.")
        base = f"http://127.0.0.1:{port}/"
        health = json.loads(self._get(base + "api/health"))
        if health != {"suite": "arus", "id": instance}:
            raise RuntimeError("Workspace instance no longer matches the local engine.")
        page = self._get(base).decode("utf-8")
        match = re.search(r'<meta\s+name="arus-token"\s+content="([A-Za-z0-9_-]{20,80})"\s*/?>', page)
        if not match:
            raise RuntimeError("Cannot authenticate the selected local Arus session.")
        return base, instance, match[1]

    def request(self, endpoint, payload=None, revision=None):
        if payload is not None and (not isinstance(revision, str) or not revision):
            raise ValueError("A fresh revision_token from project_state is required.")
        base, instance, token = self._identity()
        # Recheck identity immediately before the request; the server independently checks its token.
        if json.loads(self._get(base + "api/health")).get("id") != instance:
            raise RuntimeError("Arus instance changed. Read project_state again.")
        headers = {"X-Arus-Token": token}
        if revision is not None:
            headers["X-Arus-Revision"] = revision
        if payload is not None:
            headers["Content-Type"] = "application/json"
        return json.loads(self._get(base + "api/" + endpoint,
                         json.dumps(payload, allow_nan=False).encode() if payload is not None else None, headers))

def create_server(workspace):
    bridge = LocalArus(Path(workspace))
    mcp = FastMCP("Arus Suite", instructions=(
        "Use project_state before every mutation and provide its revision_token. "
        "Native solver completion is not physical validation. Check convergence, mesh quality "
        "and conservation. Never assume template properties fit a real installation."))

    @mcp.tool()
    def project_state() -> dict:
        """Read current project, actual input case, CAD capabilities, solver status and revision."""
        s = bridge.request("state")
        keys = ("project", "projects", "revision_token", "case", "pipeline", "cad_available", "cad_readiness",
                "cad", "surface_audit", "phase", "files", "mesh", "estimate_mb", "available_mb", "mesh_zones", "native_derived", "native_wall", "comparison", "sweep_draft", "loft_draft")
        return {k: s.get(k) for k in keys}

    @mcp.tool()
    def create_project(name: str, template: Template, revision: str) -> dict:
        """Create independent project from an existing Arus template and select it."""
        return bridge.request("project", {"action": "new", "name": name, "template": template}, revision)

    @mcp.tool()
    def open_project(project_id: str, revision: str) -> dict:
        """Select an existing project from project_state; this changes all open module windows."""
        return bridge.request("project", {"action": "open", "id": project_id}, revision)

    @mcp.tool()
    def duplicate_project(name: str, revision: str) -> dict:
        """Duplicate case inputs, not solver results, for an independent study."""
        return bridge.request("project", {"action": "duplicate", "name": name}, revision)

    @mcp.tool()
    def configure_generated_mesh(cells: list[int], dimension: Literal[2, 3],
          revision: str, cell_type: Literal["hex", "tet"] = "hex",
          refinement: int = 0, budget: int = 180000,
          grading: dict[str, dict] | None = None, refine_only: bool = False) -> dict:
        """Edit generated mesh resolutions with native validation. Cells [Nx,Ny,Nz]; 2D Nz=1. For zoned/segmented hex use refine_only=True; original topology and base counts retained."""
        return bridge.request("edit", {"action":"mesh_config", "cells":cells, "dimension":dimension,
                    "type":cell_type, "refine":refinement, "budget":budget, "grading":grading or {}, "refine_only":refine_only}, revision)

    @mcp.tool()
    def audit_native_surface(variant: Literal["original","fluid","wall"], revision: str) -> dict:
        """Read exact FoehnCraft mesh.surface STL topology report for current active project source only. Original imported STL retains original units; generated/normalized STL is mm. 15,000 triangles, 8 MiB, 256 MiB RAM. Native result can be finished but clean=false. No repair, no file mutation, not STEP/CFD acceptance."""
        return bridge.request("native/surface-audit",{"variant":variant},revision)

    @mcp.tool()
    def preview_sketch_offset(draft: dict, distance_mm: float, mode: Literal["replace","inner_loop"], revision: str) -> dict:
        """Read-only exact mitered polygon or concentric circle offset. Positive outward, negative inward; inner_loop requires negative. Strict containment, edge orientation and clearance, no topology repair. Replacing requires unlocked dimensions/constraints, inner loop preserves outer geometry. Returns candidate extrusion profile and analytic net area; no source mutation."""
        return bridge.request("cad/sketch-offset",{"draft":draft,"distance_mm":distance_mm,"mode":mode},revision)

    @mcp.tool()
    def preview_sketch_corners(points_mm: list[list[float]], corner_features: list[dict], revision: str) -> dict:
        """Read-only exact polygon corner fillet/chamfer geometry. Each feature has zero-based vertex, kind fillet/chamfer, size_mm 0.5–500 (radius or equal setback). Exact tangent, clearance, arc intersections and analytic area/perimeter. No inner holes or case mutation."""
        return bridge.request("cad/sketch-corners",{"points":points_mm,"corner_features":corner_features},revision)

    @mcp.tool()
    def preview_sketch_hole_pattern(draft: dict, selection: dict, pattern: dict, revision: str) -> dict:
        """Read-only ordinary sketch inner-profile grid or radial pattern preview. Selection kind circle/polygon and zero-based index. Grid cols/rows 1–4 and pitch_u_mm/pitch_v_mm; radial count 2–8, center_u_mm/center_v_mm pivot and signed step_deg. Returns validated cloned loops, candidate_profile and analytical net area/volume. Does not save draft or build solid."""
        return bridge.request("cad/sketch-pattern",{"draft":draft,"selection":selection,"pattern":pattern},revision)

    @mcp.tool()
    def build_sketch_extrusion(points_mm: list[list[float]], height_mm: float, revision: str,
                  plane: Literal["XY","YZ","XZ"] = "XY", offset_mm: float = 0, holes: list[dict[str,float]] | None = None, polygon_holes: list[list[list[float]]] | None=None, corner_features: list[dict] | None=None) -> dict:
        """Build genuine polygon solid with circular/polygon inner loops OR exact corner_features (fillet/chamfer), not combined. Strict geometry and analytical volume check; asynchronous CAD operation."""
        return bridge.request("cad", {"kind":"build", "parameters":{"shape":"polygon_corner_extrude" if corner_features else "extrude",
               "points":points_mm,"height":height_mm,"plane":plane,"offset":offset_mm,"holes":holes or [],"polygon_holes":polygon_holes or [],"corner_features":corner_features or []}}, revision)

    @mcp.tool()
    def build_curve_extrusion(start_mm: list[float], segments: list[dict], height_mm: float,
            revision: str, plane: Literal["XY","YZ","XZ"]="XY", offset_mm: float=0) -> dict:
        """Build closed exact OCC line, three-point circular-arc or cubic Bézier profile. Segment kind/end, arc mid or Bézier c1/c2."""
        return bridge.request("cad",{"kind":"build","parameters":{"shape":"curve_extrude","start":start_mm,
            "segments":segments,"height":height_mm,"plane":plane,"offset":offset_mm}},revision)

    @mcp.tool()
    def build_slot_or_ellipse(shape: Literal["slot_extrude","ellipse_extrude"],
            parameters: dict[str,float], revision: str, plane: Literal["XY","YZ","XZ"]="XY") -> dict:
        """Create exact slot (length,width,angle,height,cx,cy,offset) or ellipse (rx,ry,height,cx,cy,offset)."""
        return bridge.request("cad",{"kind":"build","parameters":{**parameters,"shape":shape,"plane":plane}},revision)

    @mcp.tool()
    def save_pipe_sweep_draft(points_mm: list[list[float]], diameter_mm: float, bend_radius_mm: float,
                              revision: str, expected_version: str | None = None,
                              plane: Literal["XY","YZ","XZ"]="XY", offset_mm: float=0, snap_mm: float=5, wall_thickness_mm: float=0) -> dict:
        """Save a bounded incomplete open path draft without changing geometry. Read sweep_draft from project_state first and supply its expected version (None only for a new draft); reject concurrent changes."""
        return bridge.request("cad/sweep-draft",{"expected_version":expected_version,"draft":{"points":points_mm,"diameter":diameter_mm,"bend_radius":bend_radius_mm,"plane":plane,"offset":offset_mm,"snap":snap_mm,"wall_thickness":wall_thickness_mm}},revision)

    @mcp.tool()
    def build_pipe_sweep(points_mm: list[list[float]], diameter_mm: float, bend_radius_mm: float,
                         revision: str, plane: Literal["XY","YZ","XZ"]="XY", offset_mm: float=0, wall_thickness_mm: float=0) -> dict:
        """Draw an open planar circular fluid pipe along 2–16 centreline points in mm; exact tangent constant-radius bends, no intersecting or overlapping legs. OCC verifies one solid and analytical swept volume. Optional separate physical pipe wall; fluid solid remains the mesh domain. Suggested cap boundary assignments must be confirmed before meshing."""
        return bridge.request("cad",{"kind":"build","parameters":{"shape":"sweep_pipe","points":points_mm,"diameter":diameter_mm,"bend_radius":bend_radius_mm,"plane":plane,"offset":offset_mm,"wall_thickness":wall_thickness_mm}},revision)

    @mcp.tool()
    def build_station_loft(profile_type: Literal["circle","rectangle","ellipse","mixed"], stations: list[dict], revision: str,
                           plane: Literal["XY","YZ","XZ"]="XY") -> dict:
        """Build an exact native ruled loft of 2–8 parallel stations. Each has z_mm, cx_mm, cy_mm and radius_mm (circle), radius_u_mm/radius_v_mm (ellipse) or width_mm/depth_mm (rectangle); for mixed set each station profile_type to circle, ellipse or rectangle; axial coordinates strictly increase. Exact integrated section volume and one-solid validation. Review suggested cap mapping before fluid mesh."""
        return bridge.request("cad",{"kind":"build","parameters":{"shape":"loft_stations","profile_type":profile_type,"plane":plane,"stations":stations}},revision)

    @mcp.tool()
    def save_station_loft_draft(profile_type: Literal["circle","rectangle","ellipse","mixed"], stations: list[dict], revision: str,
                                expected_version: str | None=None, plane: Literal["XY","YZ","XZ"]="XY") -> dict:
        """Persist up to eight editable loft stations including incomplete drafts, without changing CAD geometry. Read project_state.loft_draft.record.version and use exact expected version; null only for new draft."""
        return bridge.request("cad/loft-draft",{"expected_version":expected_version,"draft":{"profile_type":profile_type,"plane":plane,"stations":stations}},revision)

    @mcp.tool()
    def build_rectangular_loft(width1_mm: float, depth1_mm: float, width2_mm: float,
            depth2_mm: float, height_mm: float, revision: str, shift_x_mm: float = 0,
            shift_y_mm: float = 0, plane: Literal["XY","YZ","XZ"] = "XY", offset_mm: float = 0) -> dict:
        """Build a real ruled loft between two parallel rectangular profiles."""
        return bridge.request("cad", {"kind":"build","parameters":{"shape":"loft_rect",
            "width1":width1_mm,"depth1":depth1_mm,"width2":width2_mm,"depth2":depth2_mm,
            "height":height_mm,"shift_x":shift_x_mm,"shift_y":shift_y_mm,"plane":plane,"offset":offset_mm}},revision)

    @mcp.tool()
    def cad_edge_catalogue(revision: str) -> dict:
        """Read bounded actual OCC edge IDs, types, length/center in mm, and source STEP SHA-256. Use these IDs only with this exact hash; no screen-coordinate guesses."""
        return bridge.request("cad/edges",{"metadata_only":True},revision)

    @mcp.tool()
    def build_shell_cavity(face_ids: list[int], face_hash: str, thickness_mm: float, revision: str) -> dict:
        """Create exact inward OCC shell wall and complementary separate cavity from current envelope. Choose 1–6 planar openings from native CAD workplane catalogue; strict STEP identity, thickness 0.5–100 mm, nonoverlap/volume partition and native cap checks. Original revision unchanged; reassign cavity fluid boundaries. Not automatic conjugate heat transfer."""
        return bridge.request("cad",{"kind":"feature","parameters":{"operation":"shell_cavity","face_ids":face_ids,"face_hash":face_hash,"thickness_mm":thickness_mm}},revision)

    @mcp.tool()
    def apply_edge_feature(operation: Literal["fillet","chamfer"], edge_ids: list[int], amount_mm: float,
                           edge_hash: str, revision: str) -> dict:
        """Apply exact native CAD edge feature to current STEP; first read cad_edge_catalogue. Up to 50 distinct IDs; radius/distance 0.1–100 mm, kernel feasibility not guaranteed. Inspect run_status afterward; previous solid is preserved on failure."""
        if not re.fullmatch(r"[0-9a-f]{64}",edge_hash):raise ValueError("Expected exact STEP SHA-256 from cad_edge_catalogue")
        if not 1<=len(edge_ids)<=50 or any(type(i) is not int or not 1<=i<=200 for i in edge_ids) or len(set(edge_ids))!=len(edge_ids):raise ValueError("Select 1–50 distinct catalogue edge IDs")
        if not .1<=amount_mm<=100:raise ValueError("Radius/distance must be 0.1–100 mm")
        return bridge.request("cad",{"kind":"feature","parameters":{"operation":operation,"edges":edge_ids,"amount":amount_mm,"edge_hash":edge_hash}},revision)

    @mcp.tool()
    def apply_position_feature(operation: Literal["hole","hole_pattern","cut","union","translate","rotate"],
            parameters: dict[str,float | int | list[float]], revision: str) -> dict:
        """Apply position-based OCC feature to active CAD. Hole x/y/radius; pattern also nx/ny/sx/sy; box x/y/z/dx/dy/dz; translate offset_mm XYZ array; rotate axis_vector XYZ, pivot_mm XYZ, signed angle_deg. Preserves native fluid and existing wall, if any."""
        return bridge.request("cad", {"kind":"feature","parameters":{**parameters,"operation":operation}},revision)

    @mcp.tool()
    def circular_hole_pattern(center_mm: list[float], axis_vector: list[float], radial_vector: list[float], pitch_radius_mm: float, hole_radius_mm: float, count: int, sweep_deg: float, revision: str) -> dict:
        """Native OCC circular through-bore pattern on arbitrary plane, 2–24 holes, signed sweep degrees (360 distributes unique full-ring points; shorter sweeps include endpoints), pitched centre and in-plane start direction. Checks analytic nonoverlap, each cut and native intersection volume, one connected solid. Separate wall blocked. Prior revision preserved."""
        parameters={"operation":"circular_holes","center_mm":center_mm,"axis_vector":axis_vector,"radial_vector":radial_vector,"pitch_radius_mm":pitch_radius_mm,"hole_radius_mm":hole_radius_mm,"count":count,"sweep_deg":sweep_deg}
        return bridge.request("cad",{"kind":"feature","parameters":parameters},revision)

    @mcp.tool()
    def mesh_quality_hotspots(revision: str, field: Literal["volume","non_orthogonality","skewness","aspect_ratio","volume_ratio","closure"], operator: Literal["ge","le"], threshold: float, limit: int=10) -> dict:
        """Exact matching original single-block native mesh full-face connected components of cells satisfying inclusive quality threshold. Up to 100k cells, 25k selected, 20 listed, native volumes/field stats and actual bounding boxes. Source SHA and no mesh edits or refinement recommendation."""
        return bridge.request("mesh/hotspots",{"field":field,"operator":operator,"threshold":threshold,"limit":limit},revision)

    @mcp.tool()
    def preview_sketch_topology(draft: dict, operation: Literal["split","remove"], index: int, revision: str, fraction: float | None=None) -> dict:
        """Read-only closed ordinary polygon topology preview. Split selected zero-based edge 5–95% with compatible H/V and signed lengths subdivided; remove zero-based vertex merges compatible adjacent constraints or refuses explicit conflicts. Fixed/rounded restrictions and hole containment, candidate draft normalized; no persisted edit. Apply by saving intended draft or building its candidate profile."""
        return bridge.request("cad/sketch-topology",{"draft":draft,"operation":operation,"index":index,"fraction":fraction},revision)

    @mcp.tool()
    def mirror_cad_solid(normal: list[float], point_mm: list[float], mode: Literal["replace","join"], revision: str) -> dict:
        """Mirror the active native OCC solid about arbitrary plane normal/point (mm). Replace reflects fluid and existing wall together; Join fuses original and reflection into one connected fluid solid and is blocked when separate wall exists. Native volume/area/centroid and union checks; immutable prior revision."""
        return bridge.request("cad",{"kind":"feature","parameters":{"operation":"mirror","normal":normal,"point_mm":point_mm,"mode":mode}},revision)

    @mcp.tool()
    def rebuild_parametric_model(base: dict, steps: list[dict], revision: str) -> dict:
        """Rebuild the active replayable parametric history with changed numeric parameters; previous revision remains intact."""
        return bridge.request("cad", {"kind":"replay","parameters":{"base":base,"steps":steps}},revision)

    @mcp.tool()
    def cad_mesh_face_catalogue(revision: str) -> dict:
        """List exact active imported STEP Gmsh surface tags, group, areas and geometry_hash for selected-face local mesh sizing. Not OCC/CadQuery workplane IDs."""
        return bridge.request("cad/mesh-faces",{},revision)

    @mcp.tool()
    def prepare_cad_boundary_mapping(revision: str, geometry_hash: str) -> dict:
        """Generate a native Gmsh face catalogue on the exact current unmapped valid primitive STEP without editing its geometry. Use current CAD edge_hash as geometry_hash. Separate wall and original revision preserved, suggestions only; explicit assignment/confirmation and new mesh required."""
        return bridge.request("cad",{"kind":"map-boundaries","parameters":{"geometry_hash":geometry_hash}},revision)

    @mcp.tool()
    def assign_cad_boundaries(assignments: dict[str,str], revision: str, fluid_confirmed: bool=False) -> dict:
        """Save explicit mapped CAD face-group draft. Assign every current Gmsh face ID to inlet/outlet/wall/symmetry or lowercase role_slug name (≤32 chars); require at least one inlet/outlet role and fluid confirmation. Distinct groups carry distinct native physical names and can receive separate BCs; no remesh until requested."""
        return bridge.request("faces",{"assignments":assignments,"fluid_confirmed":fluid_confirmed},revision)

    @mcp.tool()
    def generate_cad_mesh(element_size_mm: float, revision: str,
                  max_cells: int = 180000, algorithm: Literal["hxt","delaunay"] = "hxt",
                  local_group: str = "none",
                  local_ratio: float = .6, local_distance_mm: float = 20,
                  assignments: dict[str,str] | None = None, fluid_confirmed: bool = False,
                  local_box_bounds_mm: list[float] | None = None, local_box_ratio: float = .5, local_box_transition_mm: float = 10, optimizer: Literal["standard","relocate","netgen"] = "standard", local_boxes: list[dict] | None = None, local_faces: dict | None = None) -> dict:
        """Generate native tetrahedral mesh. Optional one legacy region box or 1–3 local_boxes (each bounds_mm, ratio, transition_mm) in global mm coordinates; combine minimum size with face group refinement. Never supply both. Imported STEP requires explicit face mapping and fluid confirmation."""
        d = {"mesh_size":element_size_mm, "max_cells":max_cells, "algorithm":algorithm, "optimizer":optimizer,
             "local_group":local_group,"local_ratio":local_ratio,"local_distance_mm":local_distance_mm}
        if local_faces is not None:d["local_faces"]=local_faces
        if local_boxes is not None:
            if local_box_bounds_mm is not None:raise ValueError("Use local_boxes or legacy local_box_bounds_mm, not both")
            d["local_boxes"]=local_boxes
        if local_box_bounds_mm is not None:
            d["local_box"]={"bounds_mm":local_box_bounds_mm,"ratio":local_box_ratio,"transition_mm":local_box_transition_mm}
        if assignments is not None:
            d.update(assignments=assignments, fluid_confirmed=fluid_confirmed)
        return bridge.request("cad", {"kind":"mesh","parameters":d}, revision)

    @mcp.tool()
    def set_constant_fluid(density_kg_m3: float, viscosity_pa_s: float, revision: str) -> dict:
        """Edit constant fluid density and dynamic viscosity in an existing configured case."""
        return bridge.request("edit", {"action":"physics","density":density_kg_m3,
                                       "viscosity":viscosity_pa_s}, revision)

    @mcp.tool()
    def set_boundary(name: str, boundary_type: Literal["wall","slip-wall","symmetry","velocity-inlet",
           "mass-flow-inlet","static-pressure-inlet","static-pressure-outlet"],
           revision: str, value: float = 0.0) -> dict:
        """Assign a known existing boundary. Value: m/s, kg/s or Pa depending on type; wall stationary."""
        return bridge.request("edit", {"action":"boundary_type","boundary":name,
                          "type":boundary_type,"value":value,"velocity":[0,0,0]}, revision)

    @mcp.tool()
    def set_solver(max_iterations: int, tolerance: float, revision: str) -> dict:
        """Set iteration limit and residual tolerance through Arus validation."""
        return bridge.request("edit", {"action":"solve","iterations":max_iterations,"tolerance":tolerance}, revision)

    @mcp.tool()
    def start_run(kind: Literal["mesh", "check", "flow"], revision: str, threads: int = 2) -> dict:
        """Start the real selected solver asynchronously; poll run_status, never assume acceptance is convergence."""
        return bridge.request("run", {"kind":kind,"threads":threads}, revision)

    @mcp.tool()
    def run_status() -> dict:
        """Read phase, native summary, mesh quality, pipeline, last logs and residuals; no invented results."""
        s = bridge.request("state")
        keys = ("project","revision_token","phase","files","pipeline","mesh","quality_report","summary",
                "exchanger_summary","two_fluid_summary","vof_summary","study","estimate_mb","available_mb")
        return {**{k: s.get(k) for k in keys},
                "logs":s.get("logs", [])[-30:], "residuals":s.get("residuals", [])[-20:]}

    @mcp.tool()
    def stop_run(revision: str) -> dict:
        """Request cancellation of the active run; caller explicitly selects this action."""
        return bridge.request("stop", {}, revision)

    @mcp.tool()
    def mesh_histogram(field: Literal["volume","non_orthogonality","skewness","aspect_ratio","volume_ratio","closure"], revision: str) -> dict:
        """Read histogram computed from actual native mesh cells, not synthetic quality."""
        return bridge.request("mesh/histogram", {"field":field}, revision)

    @mcp.tool()
    def preview_mesh_segments(axis: Literal["x","y","z"], segments: list[dict[str,float | int]], revision: str, budget: int=180000) -> dict:
        """Read-only analytic preview of native generated regular hex grading segments. Each segment: to (upper position in m), cells, ratio last/first. 1–8 rows; empty means reset axis uniform; preserves other axes and guards total cells. No mutation."""
        return bridge.request("mesh/segments-preview",{"axis":axis,"segments":segments,"budget":budget},revision)

    @mcp.tool()
    def configure_mesh_segments(axis: Literal["x","y","z"], segments: list[dict[str,float | int]], revision: str, budget: int=180000) -> dict:
        """Save exact native segment settings as a new case revision. Empty segments resets selected axis to uniform at current base count. Preserves other axes, fluid and boundary conditions; mesh must be regenerated."""
        return bridge.request("edit",{"action":"mesh_segments","axis":axis,"segments":segments,"budget":budget},revision)

    @mcp.tool()
    def inspect_mesh_segments(axis: Literal["x","y","z"], revision: str) -> dict:
        """Verify actual selected native mesh point coordinates and cell count against independent segment spacing. Matching regular generated hex grid, <=250000 cells, one block, source identity and no mutation."""
        return bridge.request("mesh/segments-inspect",{"axis":axis},revision)

    @mcp.tool()
    def mesh_quality_count(field: Literal["volume","non_orthogonality","skewness","aspect_ratio","volume_ratio","closure"], operator: Literal["ge","le"], threshold: float, revision: str) -> dict:
        """Count actual owned native cells matching an inclusive threshold, without altering mesh or solver."""
        return bridge.request("mesh/filter", {"field":field,"operator":operator,"threshold":threshold}, revision)

    @mcp.tool()
    def cad_planar_faces(revision: str) -> dict:
        """Inspect actual OCC planar face frames; ID and hash are limited to current STEP revision, not boundary IDs."""
        return bridge.request("cad/workplanes", {"metadata_only":True}, revision)

    @mcp.tool()
    def list_face_sketch_drafts(revision: str) -> dict:
        """List current project planar face drafts, including old STEP revisions, with restorable status. Does not select geometry."""
        return bridge.request("cad/face-drafts",{"action":"list"},revision)

    @mcp.tool()
    def save_face_sketch_draft(revision: str, face_id: int, face_hash: str, operation: Literal["join","cut"], sketch: dict, expected_version: str | None = None) -> dict:
        """Save bounded open/closed UV polygon/rectangle/circle on the current exact STEP. Provide previous draft version when editing; null means new only. No CAD geometry change."""
        return bridge.request("cad/face-drafts",{"action":"save","face_id":face_id,"face_hash":face_hash,"operation":operation,"sketch":sketch,"expected_version":expected_version},revision)

    @mcp.tool()
    def restore_face_sketch_draft(revision: str, draft_id: str, expected_version: str) -> dict:
        """Read saved UV sketch only if its original exact STEP and native frame match active CAD. Does not apply a feature."""
        return bridge.request("cad/face-drafts",{"action":"restore","id":draft_id,"expected_version":expected_version},revision)

    @mcp.tool()
    def discard_face_sketch_draft(revision: str, draft_id: str, expected_version: str) -> dict:
        """Explicitly delete one saved face draft at the given version; does not delete CAD geometry or other drafts."""
        return bridge.request("cad/face-drafts",{"action":"discard","id":draft_id,"expected_version":expected_version},revision)

    @mcp.tool()
    def extrude_on_face(face_id: int, face_hash: str, mode: Literal["join","cut"], profile: dict, revision: str) -> dict:
        """Join outward or cut inward on selected planar face. Local profile shape extrude (points) or circle_extrude (cx, cy, radius), height 10–1000 mm. Profile must fit face, no inner holes."""
        return bridge.request("cad", {"kind":"feature","parameters":{"operation":"face_extrude","face_id":face_id,"face_hash":face_hash,"mode":mode,"profile":profile}}, revision)

    @mcp.tool()
    def solution_audit(revision: str) -> dict:
        """Read actual last-solve mass rate (kg/s), relative fraction, ledger and native mesh remediation; values absent are null, not zero. Does not modify solver."""
        data=bridge.request("result/audit",{},revision)
        if data is None:raise RuntimeError("No current completed native result; solve or restore a matching run")
        return data

    @mcp.tool()
    def compare_mesh_candidates(revision: str, budget: int | None = None) -> dict:
        """Run three independent same-STEP, same-size Gmsh candidates with native quality checks. Leaves active mesh and existing results unchanged; poll run_status study."""
        return bridge.request("study/mesh-candidates",{} if budget is None else {"budget":budget},revision)

    @mcp.tool()
    def apply_recommended_mesh(study_id: str, candidate_id: str, revision: str) -> dict:
        """Explicitly install the already verified recommended candidate as a new CAD mesh revision. Old case and results stay in history; active flow must be solved again."""
        return bridge.request("study/apply-mesh-candidate",{"study_id":study_id,"candidate_id":candidate_id},revision)

    @mcp.tool()
    def steam_properties(revision: str, pressure_pa: float | None = None, temperature_k: float | None = None, enthalpy_j_kg: float | None = None, entropy_j_kg_k: float | None = None, quality: float | None = None) -> dict:
        """Read-only native IAPWS-IF97 pure water/steam state: exact p,T / p,h / p,s / p,x / T,x / p-only / T-only. Absolute Pa, K, J/kg, J/(kg K), x mass fraction 0–1. Native SI output, not applying CFD properties."""
        args={k:v for k,v in {"pressure":pressure_pa,"temperature":temperature_k,"enthalpy":enthalpy_j_kg,"entropy":entropy_j_kg_k,"quality":quality}.items() if v is not None}
        return bridge.request("flow/steam",args,revision)

    @mcp.tool()
    def steam_saturation_table(revision: str, axis: Literal["pressure","temperature"], start: float, end: float, count: int = 10, spacing: Literal["linear","log"] = "linear") -> dict:
        """Read 2–24 actual native saturation points. Axis values in absolute Pa or K; log spacing only for pressure. No case mutation."""
        return bridge.request("flow/steam-table",{"axis":axis,"start":start,"end":end,"count":count,"spacing":spacing},revision)

    @mcp.tool()
    def native_engine_inventory() -> dict:
        """Read actual FoehnCraft system.info and system.backends, compiled kernel and advertised flow backends. No GPU runtime validation or solver selection."""
        return bridge.request("native/inventory")

    @mcp.tool()
    def native_diagnostic_codes() -> dict:
        """Read original FoehnCraft diagnostic code registry with usual severity and title. Does not diagnose the current case automatically."""
        return bridge.request("native/diagnostics")

    @mcp.tool()
    def resolve_active_case(revision: str, threads: int | None = None, max_iterations: int | None = None) -> dict:
        """Resolve the current case using native case.resolve. Preview only threads (1–64) and iteration cap (1–1000000); no mutation, no mesh check or solve. Native TOML/diagnostics and field comparison."""
        args={k:v for k,v in {"threads":threads,"max_iterations":max_iterations}.items() if v is not None}
        return bridge.request("native/resolve",args,revision)

    @mcp.tool()
    def run_native_cpu_benchmark(revision: str, preset: Literal["light","standard"]="light", cases: list[Literal["channel","cavity"]] | None=None, threads: int=2, iterations: int=10, budget_mib: int=256) -> dict:
        """Original native FoehnCraft bench.suite with pinned MIT v2.3.0 channel/cavity timing fixtures, bounded 1000–27000 approximate cells, 1–4 CPU threads, 5/10/20 iterations, 32–512 MiB native estimator cap. No_reference is unranked timing; native memory stops and unattempted sizes explicit. Measured on executing computer, not a hardware prediction. No active project changes."""
        return bridge.request("native/bench",{"preset":preset,"cases":cases if cases is not None else ["channel","cavity"],"threads":threads,"iterations":iterations,"budget_mib":budget_mib},revision)

    @mcp.tool()
    def native_session_lifecycle(revision: str, preset: Literal["steady","thermal_transient"]="steady", batch_steps: Literal[1,3,5]=3) -> dict:
        """Original bounded same-thread journal.replay lifecycle audit of a 192-cell teaching session (all nine session tool IDs). 16 call statuses and three intended diagnostics; exact authored TOML/script SHA. Replay does not return field arrays, no numeric restore equality claim or persistent interactive session; no arbitrary journal/input."""
        return bridge.request("native/session-lab",{"preset":preset,"batch_steps":batch_steps},revision)

    @mcp.tool()
    def native_ideal_oscillator(revision: str, mass_kg: float=1, stiffness_n_m: float=1000, damping_ratio: float=.2, amplitude_mm: float=5, cycles: int=2, samples_per_cycle: Literal[100,200,400]=200) -> dict:
        """Original native body.run on bounded ideal educational underdamped mass-spring-damper around fixed bias equilibrium without contact or pressure. Analytical displacement/velocity, native energy ledger and exact CSV SHA, temporary TOML, no active project or real equipment design."""
        return bridge.request("native/oscillator",{"mass_kg":mass_kg,"stiffness_n_m":stiffness_n_m,"damping_ratio":damping_ratio,"amplitude_mm":amplitude_mm,"cycles":cycles,"samples_per_cycle":samples_per_cycle},revision)

    @mcp.tool()
    def native_spring_curve(revision: str, law: Literal["linear","progressive","series","parallel"]="linear", k1_n_m: float=1000, k2_n_m: float=2500, preload_n: float=0, travel_mm: float=40, knee_mm: float=20, points: int=41) -> dict:
        """Original native body.springcurve on an isolated ideal educational spring: single linear, two-rate progressive, or two linear series/parallel without preload. Force independently checked against closed form; native numerical stiffness, exact CSV/SHA, temporary TOML. No actual equipment design, pressure load or dynamic simulation."""
        return bridge.request("native/spring",{"law":law,"k1_n_m":k1_n_m,"k2_n_m":k2_n_m,"preload_n":preload_n,"travel_mm":travel_mm,"knee_mm":knee_mm,"points":points},revision)

    @mcp.tool()
    def native_water_mie(revision: str, radius_min_um: float=.1, radius_max_um: float=10, points_per_decade: int=3, temperature_min_k: float=300, temperature_max_k: float=600, temperature_step_k: float=150) -> dict:
        """Original native radiation.mie water droplets with built-in liquid-water refractive index at 25 C only. Radius in micrometres, temperature is Planck radiation weighting, not water temperature. Actual native logarithmic and temperature grids, Qabs/Qsca/g/visible extinction, exact native JSON and SHA; isolated no active case edits or arbitrary file paths."""
        return bridge.request("native/mie",{"radius_min_um":radius_min_um,"radius_max_um":radius_max_um,"points_per_decade":points_per_decade,"temperature_min_k":temperature_min_k,"temperature_max_k":temperature_max_k,"temperature_step_k":temperature_step_k},revision)

    @mcp.tool()
    def run_native_scalar_benchmark(revision: str, preset: Literal["light","standard"]="light", problem: Literal["diffusion","advection"]="advection", schemes: list[Literal["central","upwind"]] | None=None, backend: Literal["cpu","cpu-serial"]="cpu-serial", threads: int=1, target: Literal["scheme","second_order"]="scheme") -> dict:
        """Actual original FoehnCraft study.scalar on bounded isolated manufactured unit-box hex meshes. Compare central/upwind L2/Linf and independently checked convergence order; scheme-specific or common second-order native expectation. Native failed-checks preserved, no active case changes."""
        return bridge.request("native/scalar",{"preset":preset,"problem":problem,"schemes":schemes if schemes is not None else ["central","upwind"],"backend":backend,"threads":threads,"target":target},revision)

    @mcp.tool()
    def run_native_poisson_benchmark(revision: str, preset: Literal["light","standard"]="standard", solvers: list[Literal["amg","amg-double","jacobi"]] | None=None, backends: list[Literal["cpu","cpu-serial"]] | None=None, threads: int=2, repeat: int=1, max_iteration_ratio: float=1.5) -> dict:
        """Actual original native study.poisson on isolated manufactured unit-box hex grids. Light 64/512/4096 cells, standard 512/4096/32768; CPU 1–4 threads, 1–3 repeats. Reports actual iteration/residual/timing and failed-checks (not hidden). No active case edits or arbitrary inputs."""
        return bridge.request("native/poisson",{"preset":preset,"solvers":solvers if solvers is not None else ["amg","amg-double","jacobi"],"backends":backends if backends is not None else ["cpu","cpu-serial"],"threads":threads,"repeat":repeat,"max_iteration_ratio":max_iteration_ratio},revision)

    @mcp.tool()
    def native_case_schema(revision: str, mode: Literal["inventory","search","detail"]="inventory", schema_sha256: str | None=None, scope: Literal["all","section","definition"]="all", group: str="", query: str="", offset: int=0, limit: int=25, pointer: str="") -> dict:
        """Browse actual native D77 case.schema, not Arus editor coverage. Inventory returns schema SHA and groups. Search needs same SHA and supports paginated group/query, exact x-unit and x-runtime keys from engine. Detail needs same SHA and indexed JSON pointer; returns exact native schema fragment and local references."""
        args={"mode":mode}
        if mode=="search":args.update(schema_sha256=schema_sha256,scope=scope,group=group,query=query,offset=offset,limit=limit)
        elif mode=="detail":args.update(schema_sha256=schema_sha256,pointer=pointer)
        return bridge.request("native/schema",args,revision)

    @mcp.tool()
    def preview_native_expression(source: str, allowed: str, constants: dict[str, float], points: list[list[float]], revision: str) -> dict:
        """Compile and evaluate an expression with actual FoehnCraft D53 native compiler. Allowed subset xyzt, up to 16 finite numeric constants, 1–128 explicit [x,y,z,t] samples. Native null means undefined/nonfinite, not zero. No raw env, table files, boundary edits or solve."""
        return bridge.request("native/expression",{"source":source,"allowed":allowed,"constants":constants,"points":points},revision)

    @mcp.tool()
    def native_case_migration(revision: str, mode: Literal["preview","apply"]="preview", case_sha256: str | None = None, candidate_sha256: str | None = None) -> dict:
        """Preview original FoehnCraft case.upgrade on temporary copy; shows exact diff and hashes. Apply only on explicit user instruction, with both preview hashes: saves a new sibling case revision after native resolver check, preserves original and old runs. No arbitrary files or paths accepted."""
        args={"mode":mode,**{k:v for k,v in {"case_sha256":case_sha256,"candidate_sha256":candidate_sha256}.items() if v is not None}}
        return bridge.request("native/upgrade",args,revision)

    @mcp.tool()
    def estimate_active_case(revision: str, threads: int | None = None, max_iterations: int | None = None) -> dict:
        """Read native case.estimate cost for the selected active case only. Bounded mesh scope, preview CPU threads and iteration cap; no solver run or changes. Bytes are estimates, not measured peaks; missing wall time stays null."""
        args={k:v for k,v in {"threads":threads,"max_iterations":max_iterations}.items() if v is not None}
        return bridge.request("native/estimate",args,revision)

    @mcp.tool()
    def sample_velocity_vectors(revision: str, mode: Literal["slice","surface","wire"]="slice", axis: Literal["x","y","z"]="z", position: float=.5, scope: Literal["display","volume"]="display", limit: int=200, scale: float=1.0, length_mode: Literal["magnitude","direction"]="magnitude", frame: int | None=None) -> dict:
        """Read actual native velocity vector samples from selected original flow field or saved transient frame, at native cell centres or actual cut/surface face centres. Deterministic bounded samples, actual components m/s and separately scaled display length. Diagnostic results labelled; no mutation or derived fields."""
        return bridge.request("velocity-vectors",{"mode":mode,"axis":axis,"position":position,"frame":frame,"vectors":{"scope":scope,"limit":limit,"scale":scale,"length_mode":length_mode}},revision)

    @mcp.tool()
    def audit_native_wall(revision: str, series: str | None=None, metric: Literal["y_plus","u_tau","pressure","shear_magnitude"] | None=None, source_sha256: str | None=None, lower: float | None=None, upper: float | None=None) -> dict:
        """Read exact wall-face samples from native result.page catalogue and original FoehnCraft steady accepted wall CSV. First call without series for catalogue; query requires its source hash and metric. Native y+ only if exported, optional user y+ band, unweighted face samples and original coordinates. No interpolation or file mutation."""
        args={"mode":"catalogue"} if series is None else {"mode":"query","series":series,"metric":metric,"source_sha256":source_sha256,"lower":lower,"upper":upper}
        return bridge.request("native/wall",args,revision)

    @mcp.tool()
    def compare_flow_runs(baseline_run_id: str, field: Literal["speed","velocity_x","velocity_y","velocity_z","pressure","temperature"], revision: str) -> dict:
        """Exact signed current minus baseline scalar on a matching accepted steady native mesh, no interpolation. Returns unweighted cell statistics and visualization key. Original source remains unchanged; 100,000 cells, 64 MiB per field file, 512 MiB available RAM."""
        return bridge.request("post/compare",{"baseline_run_id":baseline_run_id,"field":field},revision)

    @mcp.tool()
    def export_native_dataset(fields: list[str], revision: str, fidelity: int | None=None) -> dict:
        """Export native FoehnCraft post.dataset for accepted selected steady single-block flow run. Choose 1–8 actual state.native_dataset fields. Optional user mesh-fidelity label 0–100. Creates a new HDF5 under current project exports/ and returns hash, counts, field and provenance metadata, project-relative file. No arbitrary paths; HDF5 embeds local source paths; solver data, not physical validation."""
        return bridge.request("native/dataset",{"fields":fields,"fidelity":fidelity},revision)

    @mcp.tool()
    def native_datum_planes(planes: list[dict], revision: str) -> dict:
        """Native post.datums on 1–4 axis-aligned requested planes of the selected matching steady restart. Each plane: axis x/y/z, position .01–.99 of native bounds, direction ±1, snap cut/faces. Actual area, signed mass/volume flow and native averages; exact flag is native integration, requested coordinate may snap. Source run/case unchanged."""
        return bridge.request("native/datums",{"planes":planes},revision)

    @mcp.tool()
    def native_advanced_datums(datums: list[dict], revision: str) -> dict:
        """Native steady post.datums for 1–4 geometries in domain coordinates (m): shape plane(point,normal), disc(point,normal,radius), rectangle(point,normal,up,width,height), boundary(boundary from selected native result), box(lower,upper), cylinder(start,end,radius). Signed flux or native volume average; nominal measure separately, cut/volume approximations and native exact flag. No source mutation or arbitrary files."""
        return bridge.request("native/advanced-datums",{"datums":datums},revision)

    @mcp.tool()
    def derive_native_fields(fields: list[Literal["vorticity","q-criterion","lambda2","enstrophy","strain-rate"]], revision: str) -> dict:
        """Compute actual FoehnCraft post.derive fields from selected matching steady run restart; bounded 100000 cells/64 MiB restart. Returns native field extrema, iteration and scoped identity; no arbitrary paths or overrides. Source run remains unchanged, data retained only in the active Workbench session."""
        return bridge.request("native/derived",{"fields":fields},revision)

    @mcp.tool()
    def native_result_page(revision: str, series: str | None = None, source_sha256: str | None = None, cursor: str | None = None, limit: int = 25, types: list[str] | None = None) -> dict:
        """Read original native result.page for selected matching completed/diagnostic flow run. First call without series; reuse source_sha256 and native continuation. No arbitrary paths or run selection."""
        args={k:v for k,v in {"series":series,"source_sha256":source_sha256,"cursor":cursor,"limit":limit if series else None,"types":types}.items() if v is not None}
        return bridge.request("native/result-page",args,revision)

    return mcp

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Explicit workspace of the running Arus engine")
    args = parser.parse_args()
    create_server(args.data).run(transport="stdio")

if __name__ == "__main__":
    main()
