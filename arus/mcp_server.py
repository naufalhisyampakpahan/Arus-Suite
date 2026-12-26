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
        keys = ("project", "projects", "revision_token", "case", "pipeline", "cad_available",
                "cad", "phase", "mesh", "estimate_mb", "available_mb", "mesh_zones")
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
    def build_sketch_extrusion(points_mm: list[list[float]], height_mm: float, revision: str,
                  plane: Literal["XY","YZ","XZ"] = "XY", offset_mm: float = 0, holes: list[dict[str,float]] | None = None) -> dict:
        """Build a genuine closed solid from a polygon sketch; asynchronous CAD operation."""
        return bridge.request("cad", {"kind":"build", "parameters":{"shape":"extrude",
               "points":points_mm,"height":height_mm,"plane":plane,"offset":offset_mm,"holes":holes or []}}, revision)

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
    def build_rectangular_loft(width1_mm: float, depth1_mm: float, width2_mm: float,
            depth2_mm: float, height_mm: float, revision: str, shift_x_mm: float = 0,
            shift_y_mm: float = 0, plane: Literal["XY","YZ","XZ"] = "XY", offset_mm: float = 0) -> dict:
        """Build a real ruled loft between two parallel rectangular profiles."""
        return bridge.request("cad", {"kind":"build","parameters":{"shape":"loft_rect",
            "width1":width1_mm,"depth1":depth1_mm,"width2":width2_mm,"depth2":depth2_mm,
            "height":height_mm,"shift_x":shift_x_mm,"shift_y":shift_y_mm,"plane":plane,"offset":offset_mm}},revision)

    @mcp.tool()
    def apply_position_feature(operation: Literal["hole","hole_pattern","cut","union"],
            parameters: dict[str,float | int], revision: str) -> dict:
        """Apply position-based OCC feature to active CAD. Hole x/y/radius; pattern also nx/ny/sx/sy; box x/y/z/dx/dy/dz."""
        return bridge.request("cad", {"kind":"feature","parameters":{**parameters,"operation":operation}},revision)

    @mcp.tool()
    def rebuild_parametric_model(base: dict, steps: list[dict], revision: str) -> dict:
        """Rebuild the active replayable parametric history with changed numeric parameters; previous revision remains intact."""
        return bridge.request("cad", {"kind":"replay","parameters":{"base":base,"steps":steps}},revision)

    @mcp.tool()
    def generate_cad_mesh(element_size_mm: float, revision: str,
                  max_cells: int = 180000, algorithm: Literal["hxt","delaunay"] = "hxt",
                  local_group: Literal["none","wall","inlet","outlet","symmetry"] = "none",
                  local_ratio: float = .6, local_distance_mm: float = 20,
                  assignments: dict[str,str] | None = None, fluid_confirmed: bool = False,
                  local_box_bounds_mm: list[float] | None = None, local_box_ratio: float = .5, local_box_transition_mm: float = 10, optimizer: Literal["standard","relocate","netgen"] = "standard") -> dict:
        """Generate native tetrahedral mesh. Optional global-coordinate mm region box [xmin,xmax,ymin,ymax,zmin,zmax] combines with face group sizing. Imported STEP requires explicit face mapping and fluid confirmation."""
        d = {"mesh_size":element_size_mm, "max_cells":max_cells, "algorithm":algorithm, "optimizer":optimizer,
             "local_group":local_group,"local_ratio":local_ratio,"local_distance_mm":local_distance_mm}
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
        keys = ("project","revision_token","phase","pipeline","mesh","quality_report","summary",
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
    def estimate_active_case(revision: str, threads: int | None = None, max_iterations: int | None = None) -> dict:
        """Read native case.estimate cost for the selected active case only. Bounded mesh scope, preview CPU threads and iteration cap; no solver run or changes. Bytes are estimates, not measured peaks; missing wall time stays null."""
        args={k:v for k,v in {"threads":threads,"max_iterations":max_iterations}.items() if v is not None}
        return bridge.request("native/estimate",args,revision)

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
