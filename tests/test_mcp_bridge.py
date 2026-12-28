"""End-to-end optional MCP test using real stdio client and the pinned solver."""
import asyncio
import math
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from arus.core import find_solver
from arus.server import Workbench, ThreadingHTTPServer, Handler
import importlib.util
MCP_AVAILABLE = importlib.util.find_spec("mcp") is not None

@unittest.skipUnless(MCP_AVAILABLE, "Optional MCP SDK not installed")
class MCPBridgeTests(unittest.TestCase):
    def test_no_workspace(self):
        from arus.mcp_server import LocalArus
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "Open Arus"):
                LocalArus(Path(tmp)).request("state")

    def test_core_stdio(self):
        """The complete native core path also runs without optional CAD dependencies."""
        self._run_stdio(require_cad=False)

    def test_real_stdio(self):
        """Full native CAD/MCP path: absence of the CAD worker is a failure, not a skip."""
        self._run_stdio(require_cad=True)

    def test_prepare_mapping_stdio(self):
        if os.environ.get("ARUS_TEST_EXPECT_CAD")=="0":self.skipTest("CAD explicitly absent")
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from tests.test_rigid_transform import wait
        with tempfile.TemporaryDirectory() as tmp:
            srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.instance_id="mapping-stdio";srv.app=Workbench(tmp,find_solver())
            srv.app.cad_start("build",{"shape":"box","length":100,"width":80,"height":50});wait(srv.app)
            Path(tmp,".suite-instance.json").write_text(json.dumps({"port":srv.server_port,"id":srv.instance_id}),encoding="utf8")
            thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
            async def run():
                params=StdioServerParameters(command=sys.executable,args=["-m","arus.mcp_server","--data",tmp],env=dict(os.environ))
                async with stdio_client(params) as (r,w),ClientSession(r,w) as session:
                    await session.initialize()
                    async def call(name,args=None):
                        result=await session.call_tool(name,args or {});self.assertFalse(result.isError,result.content)
                        return result.structuredContent or json.loads(result.content[0].text)
                    old=await call("project_state");self.assertFalse(old["cad"].get("meshable",False))
                    await call("prepare_cad_boundary_mapping",{"revision":old["revision_token"],"geometry_hash":old["cad"]["edge_hash"]})
                    for _ in range(200):
                        st=await call("run_status")
                        if st["phase"]!="running":break
                        await asyncio.sleep(.1)
                    self.assertEqual(st["phase"],"done",st["logs"])
                    mapped=await call("project_state");self.assertEqual(mapped["cad"]["geometry_hash"],old["cad"]["edge_hash"]);self.assertEqual(mapped["cad"]["boundary_mapping_proof"]["face_count"],6);self.assertFalse(mapped["cad"]["draft_confirmed"])
            try:asyncio.run(run())
            finally:srv.shutdown();srv.server_close();thread.join()

    def _run_stdio(self, require_cad):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def workflow(workspace):
            params = StdioServerParameters(command=sys.executable,
                args=["-m","arus.mcp_server","--data",workspace], env=dict(os.environ))
            async with stdio_client(params) as (r,w), ClientSession(r,w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                self.assertEqual(len(tools),74)
                self.assertIn("prepare_cad_boundary_mapping",[t.name for t in tools])
                async def call(name, args=None, error=False):
                    result = await session.call_tool(name,args or {})
                    self.assertEqual(bool(result.isError),error,result.content)
                    if error:return result.content
                    return result.structuredContent or json.loads(result.content[0].text)
                async def done():
                    for i in range(400):
                        s=await call("run_status")
                        if s["phase"]!="running":
                            self.assertEqual(s["phase"],"done",s["logs"])
                            return s
                        await asyncio.sleep(.1)
                    self.fail("Native run timed out")
                initial=await call("project_state")
                revision=initial["revision_token"]
                dargs={"points_mm":[[0,0]],"diameter_mm":24,"bend_radius_mm":35,"wall_thickness_mm":3,"revision":revision}
                pipe_draft=(await call("save_pipe_sweep_draft",dargs))["record"]
                self.assertEqual((await call("project_state"))["sweep_draft"]["record"],pipe_draft)
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("save_pipe_sweep_draft",dargs,error=True)
                largs={"profile_type":"circle","stations":[{"z_mm":0,"cx_mm":0,"cy_mm":0,"radius_mm":20}],"revision":revision}
                loft_draft=(await call("save_station_loft_draft",largs))["record"]
                self.assertEqual((await call("project_state"))["loft_draft"]["record"],loft_draft);await call("save_station_loft_draft",largs,error=True)
                mixed_draft=await call("save_station_loft_draft",{"profile_type":"mixed","stations":[{"profile_type":"circle","z_mm":0,"cx_mm":0,"cy_mm":0,"radius_mm":25},{"profile_type":"rectangle","z_mm":100,"cx_mm":0,"cy_mm":0,"width_mm":60,"depth_mm":40}],"revision":revision,"expected_version":loft_draft["version"]})
                self.assertEqual(mixed_draft["record"]["draft"]["stations"][1]["profile_type"],"rectangle")
                elliptic_draft=await call("save_station_loft_draft",{"profile_type":"ellipse","stations":[{"z_mm":0,"cx_mm":0,"cy_mm":0,"radius_u_mm":30,"radius_v_mm":15}],"revision":revision,"expected_version":mixed_draft["record"]["version"]})
                self.assertEqual(elliptic_draft["record"]["draft"]["stations"][0]["radius_v_mm"],15)
                expected=os.getenv("ARUS_TEST_EXPECT_CAD")
                if expected is not None:
                    self.assertIn(expected, ("0","1"))
                    self.assertEqual(initial["cad_available"], expected=="1")
                if require_cad:
                    self.assertTrue(initial["cad_available"], "Full CAD/MCP test requires the actual CadQuery/Gmsh worker")
                inv=await call("native_engine_inventory")
                self.assertEqual(inv["flow_backends"],inv["info"]["flow_backends"])
                codes=await call("native_diagnostic_codes")
                self.assertGreater(len(codes["codes"]),300)
                await call("audit_native_surface",{"variant":"fluid","revision":revision},error=True)
                corner=await call("preview_sketch_corners",{"revision":revision,"points_mm":[[-40,-30],[40,-30],[40,30],[-40,30]],"corner_features":[{"vertex":0,"kind":"fillet","size_mm":5},{"vertex":2,"kind":"chamfer","size_mm":8}]})
                self.assertAlmostEqual(corner["area_mm2"],4762.634954084936,places=8)
                self.assertEqual(len(corner["corner_features"]),2);self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("preview_sketch_corners",{"revision":"stale","points_mm":[],"corner_features":[]},error=True)
                od={"mode":"rectangle","points":[[0,0],[80,60]],"height":100,"closed":True,"lockWidth":True}
                off=await call("preview_sketch_offset",{"revision":revision,"draft":od,"distance_mm":-5,"mode":"inner_loop"});self.assertAlmostEqual(off["net_area_mm2"],1300)
                self.assertEqual(len(off["candidate_profile"]["polygon_holes"]),1)
                await call("preview_sketch_offset",{"revision":revision,"draft":od,"distance_mm":5,"mode":"replace"},error=True)
                await call("preview_sketch_offset",{"revision":"stale","draft":od,"distance_mm":-5,"mode":"inner_loop"},error=True)
                self.assertEqual((await call("project_state"))["revision_token"],revision)

                pattern=await call("preview_sketch_hole_pattern",{"revision":revision,"draft":{"mode":"rectangle","points":[[-50,-50],[50,50]],"closed":True,"height":100,"holes":[{"x":-25,"y":-25,"radius":5}]},"selection":{"kind":"circle","index":0},"pattern":{"kind":"grid","cols":2,"rows":2,"pitch_u_mm":20,"pitch_v_mm":20}})
                self.assertEqual(pattern["new_instances"],3);self.assertEqual(len(pattern["candidate_profile"]["holes"]),4);self.assertAlmostEqual(pattern["net_area_mm2"],10000-4*3.141592653589793*25)
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("preview_sketch_hole_pattern",{"revision":"stale","draft":{},"selection":{},"pattern":{}},error=True)
                poisson=await call("run_native_poisson_benchmark",{"revision":revision,"preset":"light","solvers":["amg","jacobi"],"backends":["cpu"],"max_iteration_ratio":1.5})
                self.assertEqual(poisson["status"],"failed-checks");self.assertEqual(poisson["exit_code"],2);self.assertEqual(poisson["native"]["iteration_ratios"],[["amg",5.5]])
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("run_native_poisson_benchmark",{"revision":"stale"},error=True)
                lifecycle=await call("native_session_lifecycle",{"revision":revision,"preset":"thermal_transient","batch_steps":3})
                self.assertEqual(lifecycle["native_tool"],"journal.replay");self.assertEqual(lifecycle["verified_calls"],16);self.assertEqual(lifecycle["expected_rejections"],3);self.assertEqual(lifecycle["different"],0)
                await call("native_session_lifecycle",{"revision":"stale"},error=True)
                poly={"mode":"polygon","points":[[0,0],[100,0],[100,80],[0,80]],"height":20,"closed":True,"constraints":[{"kind":"horizontal","edge":0},{"kind":"length","edge":0,"delta":100}]}
                split=await call("preview_sketch_topology",{"revision":revision,"draft":poly,"operation":"split","index":0,"fraction":.4})
                self.assertEqual(len(split["candidate_draft"]["points"]),5);self.assertEqual(split["net_area_mm2"],8000);self.assertEqual(split["constraints_after"],4)
                await call("preview_sketch_topology",{"revision":"stale","draft":poly,"operation":"split","index":0,"fraction":.4},error=True)
                oscillator=await call("native_ideal_oscillator",{"revision":revision,"cycles":1,"samples_per_cycle":100})
                self.assertEqual(oscillator["native_tool"],"body.run");self.assertEqual(len(oscillator["rows"]),101);self.assertLess(oscillator["normalized_lift_error"],1e-4)
                await call("native_ideal_oscillator",{"revision":"stale"},error=True)
                await call("native_ideal_oscillator",{"revision":revision,"damping_ratio":1},error=True)
                spring=await call("native_spring_curve",{"revision":revision,"law":"series","k1_n_m":1000,"k2_n_m":3000,"points":5})
                self.assertEqual(spring["native_tool"],"body.springcurve");self.assertAlmostEqual(spring["native"]["points"][-1]["force"],30,places=7);self.assertEqual(len(spring["native_csv_sha256"]),64)
                await call("native_spring_curve",{"revision":"stale"},error=True)
                await call("native_spring_curve",{"revision":revision,"law":"series","preload_n":10},error=True)
                mie=await call("native_water_mie",{"revision":revision})
                self.assertEqual(mie["native_tool"],"radiation.mie");self.assertEqual(len(mie["native_table"]["radius"]),7);self.assertEqual(mie["native_table"]["temperature"],[300,450,600]);self.assertEqual(len(mie["native_table_sha256"]),64)
                await call("native_water_mie",{"revision":"stale"},error=True)
                await call("native_water_mie",{"revision":revision,"radius_min_um":0},error=True)
                scalar=await call("run_native_scalar_benchmark",{"revision":revision,"target":"second_order"})
                self.assertEqual(scalar["status"],"failed-checks");self.assertEqual(scalar["reports"][0]["status"],"finished")
                self.assertAlmostEqual(scalar["reports"][1]["native"]["orders"][-1],.8054275515949589)
                await call("run_native_scalar_benchmark",{"revision":"stale"},error=True)
                seg=[{"to":.05,"cells":4,"ratio":4},{"to":.45,"cells":8,"ratio":1},{"to":.5,"cells":4,"ratio":.25}]
                segment=await call("preview_mesh_segments",{"axis":"y","segments":seg,"budget":20000,"revision":revision})
                self.assertAlmostEqual(segment["metrics"]["first_m"],.005490135616984009)
                await call("preview_mesh_segments",{"axis":"y","segments":seg,"budget":64,"revision":revision},error=True)
                await call("inspect_mesh_segments",{"axis":"y","revision":"stale"},error=True)

                bench=await call("run_native_cpu_benchmark",{"revision":revision,"preset":"standard","cases":["cavity"],"budget_mib":32,"threads":1})
                self.assertEqual(bench["reports"][0]["status"],"out_of_memory");self.assertEqual(len(bench["unattempted"]),1)
                bench=await call("run_native_cpu_benchmark",{"revision":revision,"preset":"light","cases":["channel"],"budget_mib":256,"threads":1})
                self.assertEqual([q["status"] for q in bench["reports"]],["no_reference","no_reference"]);self.assertGreater(bench["reports"][0]["native"]["metrics"]["mcell_iterations_per_s"],0)
                await call("run_native_cpu_benchmark",{"revision":"stale"},error=True)

                self.assertEqual((await call("project_state"))["revision_token"],revision)

                schema=await call("native_case_schema",{"revision":revision})
                self.assertEqual((schema["sections"],schema["definitions"],schema["indexed_nodes"]),(50,283,2758))
                found=await call("native_case_schema",{"revision":revision,"mode":"search","schema_sha256":schema["schema_sha256"],"query":"max_iterations"})
                self.assertEqual(found["rows"][0]["path"],"Settings.max_iterations")
                detail=await call("native_case_schema",{"revision":revision,"mode":"detail","schema_sha256":schema["schema_sha256"],"pointer":found["rows"][0]["pointer"]})
                self.assertEqual(detail["schema"]["default"],2000);self.assertIs(detail["schema"]["x-runtime"],True)
                await call("native_case_schema",{"revision":revision,"mode":"detail","schema_sha256":"stale","pointer":found["rows"][0]["pointer"]},error=True)
                expression=await call("preview_native_expression",{"revision":revision,"source":"A*x+t","allowed":"xt","constants":{"A":2.0},"points":[[1.,0.,0.,0.],[2.,0.,0.,.5]]})
                self.assertEqual([r["value"] for r in expression["samples"]],[2.0,4.5])
                self.assertEqual(expression["revision_token"],revision)
                undefined=await call("preview_native_expression",{"revision":revision,"source":"1/(x-x)","allowed":"x","constants":{},"points":[[1.,0.,0.,0.]]})
                self.assertEqual(undefined["undefined_count"],1);self.assertIsNone(undefined["samples"][0]["value"])
                await call("preview_native_expression",{"revision":"stale","source":"x","allowed":"x","constants":{},"points":[[1.,0.,0.,0.]]},error=True)
                migration=await call("native_case_migration",{"revision":revision})
                self.assertTrue(migration["changed"]);self.assertEqual(migration["target_format"],"0.7")
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("native_case_migration",{"revision":"stale"},error=True)
                await call("native_case_migration",{"mode":"apply","revision":revision,"case_sha256":"wrong","candidate_sha256":"wrong"},error=True)
                resolved=await call("resolve_active_case",{"revision":revision,"threads":2,"max_iterations":120})
                self.assertEqual(resolved["native"]["status"],"finished")
                self.assertIn("max_iterations = 120",resolved["native"]["result"]["toml"])
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("resolve_active_case",{"revision":"stale"},error=True)
                await call("resolve_active_case",{"revision":revision,"threads":0},error=True)
                estimate=await call("estimate_active_case",{"revision":revision,"threads":2,"max_iterations":120})
                self.assertEqual(estimate["native"]["result"]["steps"],[120])
                self.assertEqual(estimate["native"]["result"]["cells"],1536)
                self.assertIsNone(estimate["native"]["result"]["wall_time"])
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("estimate_active_case",{"revision":"stale"},error=True)
                await call("estimate_active_case",{"revision":revision,"max_iterations":0},error=True)
                steam=await call("steam_properties",{"revision":revision,"pressure_pa":1e5,"quality":.4})
                self.assertAlmostEqual(steam["native"]["state"]["temperature"],372.7559186,places=5)
                self.assertIsNone(steam["native"]["state"]["viscosity"])
                table=await call("steam_saturation_table",{"revision":revision,"axis":"pressure","start":1e5,"end":1e6,"count":3})
                self.assertEqual(len(table["rows"]),3)
                self.assertEqual((await call("project_state"))["revision_token"],revision)
                await call("steam_properties",{"revision":revision,"pressure_pa":1e5,"quality":2},error=True)
                await call("configure_generated_mesh", {"cells":[12,4,4],"dimension":3,"revision":revision,"budget":20000})
                await call("start_run",{"kind":"flow","revision":revision},error=True)
                state=await call("project_state")
                self.assertEqual(state["case"]["mesh"]["generate"]["cells"],[12,4,4])
                await call("start_run",{"kind":"mesh","revision":state["revision_token"]})
                mesh=await done()
                self.assertEqual(mesh["quality_report"]["quality"]["cells"],192)
                q=await call("mesh_histogram",{"field":"volume","revision":mesh["revision_token"]})
                self.assertEqual(q["cells"],192)
                cnt=await call("mesh_quality_count",{"field":"volume","operator":"ge","threshold":0,"revision":mesh["revision_token"]})
                self.assertEqual(cnt["matched_cells"],192)
                self.assertEqual(cnt["total_cells"],192)
                await call("mesh_quality_count",{"field":"volume","operator":"le","threshold":0,"revision":revision},error=True)
                hot=await call("mesh_quality_hotspots",{"revision":mesh["revision_token"],"field":"volume","operator":"ge","threshold":0,"limit":5})
                self.assertEqual(hot["matched_cells"],192);self.assertEqual(hot["component_count"],1);self.assertEqual(hot["listed"][0]["cells"],192);self.assertEqual(len(hot["mesh_file_sha256"]),64)
                await call("mesh_quality_hotspots",{"revision":"stale","field":"volume","operator":"ge","threshold":0},error=True)
                await call("start_run",{"kind":"flow","revision":mesh["revision_token"]})
                flow=await done()
                self.assertEqual(flow["pipeline"]["post"]["state"],"ready")
                self.assertTrue(flow["summary"]["solves"][-1]["converged"])
                vectors=await call("sample_velocity_vectors",{"revision":flow["revision_token"],"scope":"volume","limit":32})
                self.assertEqual((vectors["candidate_count"],vectors["sample_count"]),(192,32));self.assertEqual(len(vectors["rows"][0]["velocity_m_s"]),3);self.assertEqual(vectors["run_status"],"done")
                await call("sample_velocity_vectors",{"revision":"stale"},error=True)
                dataset=await call("export_native_dataset",{"revision":flow["revision_token"],"fields":["velocity","pressure"],"fidelity":2})
                self.assertEqual(dataset["cells"],192);self.assertEqual(dataset["interior_faces"],464);self.assertEqual(dataset["boundary_faces"],224)
                self.assertTrue(dataset["relative_file"].startswith("exports/Arus-dataset-"));self.assertEqual(len(dataset["dataset_sha256"]),64)
                self.assertEqual((await call("project_state"))["revision_token"],flow["revision_token"])
                await call("export_native_dataset",{"revision":"stale","fields":["pressure"]},error=True)
                datum=await call("native_datum_planes",{"revision":flow["revision_token"],"planes":[{"axis":"x","position":.5,"direction":-1,"snap":"faces"}]})
                self.assertEqual(datum["native_tool"],"post.datums");self.assertTrue(datum["planes"][0]["exact"]);self.assertAlmostEqual(datum["planes"][0]["values"]["mass_flow"],-.03,places=9)
                advanced=await call("native_advanced_datums",{"revision":flow["revision_token"],"datums":[{"shape":"boundary","boundary":"xmin"},{"shape":"disc","point":[1,.25,.25],"normal":[1,0,0],"radius":.1}]})
                self.assertEqual(advanced["native_tool"],"post.datums");self.assertTrue(advanced["datums"][0]["exact"]);self.assertAlmostEqual(advanced["datums"][0]["values"]["mass_flow"],-.03,places=9);self.assertFalse(advanced["datums"][1]["exact"])
                await call("native_advanced_datums",{"revision":"stale","datums":[{"shape":"boundary","boundary":"xmin"}]},error=True)
                self.assertEqual((await call("project_state"))["revision_token"],flow["revision_token"])
                native_derived=await call("derive_native_fields",{"revision":flow["revision_token"],"fields":["vorticity","q-criterion"]})
                self.assertEqual(native_derived["cells"],192);self.assertEqual(native_derived["native_tool"],"post.derive");self.assertEqual(len(native_derived["fields"]),5)
                self.assertEqual((await call("project_state"))["revision_token"],flow["revision_token"])
                self.assertEqual((await call("project_state"))["native_derived"]["current"]["key"],native_derived["key"])
                await call("derive_native_fields",{"revision":"stale","fields":["vorticity"]},error=True)
                wall=await call("audit_native_wall",{"revision":flow["revision_token"]})
                wallrow=next(q for q in wall["walls"] if q["series"]=="wall_ymin");self.assertNotIn("y_plus",wallrow["metrics"])
                wall_data=await call("audit_native_wall",{"revision":flow["revision_token"],"series":"wall_ymin","metric":"shear_magnitude","source_sha256":wall["source_sha256"]})
                self.assertEqual(wall_data["stats"]["count"],48);self.assertGreater(wall_data["stats"]["max"],0)
                await call("audit_native_wall",{"revision":flow["revision_token"],"series":"wall_ymin","metric":"y_plus","source_sha256":wall["source_sha256"]},error=True)
                await call("audit_native_wall",{"revision":"stale"},error=True)

                pages=await call("native_result_page",{"revision":flow["revision_token"]})
                page=await call("native_result_page",{"revision":flow["revision_token"],"series":"residuals","source_sha256":pages["source_sha256"],"limit":2})
                self.assertEqual(page["native"]["result"]["first"],0)
                self.assertEqual(len(page["native"]["result"]["rows"]),2)
                await call("native_result_page",{"revision":revision},error=True)
                a=await call("solution_audit",{"revision":flow["revision_token"]})
                s=flow["summary"]["solves"][-1]
                self.assertEqual(a["mass"]["relative"],s["balance"]["last"]["mass"]["relative"])
                self.assertEqual(a["mass"]["imbalance_kg_s"],s["balance"]["last"]["mass"]["imbalance"])
                self.assertEqual(a["remediation"]["changes"],(s.get("remediation") or {}).get("changes",[]))
                await call("solution_audit",{"revision":revision},error=True)
                first_run=flow["files"]
                await call("compare_flow_runs",{"baseline_run_id":first_run,"field":"speed","revision":flow["revision_token"]},error=True)
                await call("set_boundary",{"name":"xmin","boundary_type":"velocity-inlet","value":.15,"revision":flow["revision_token"]})
                new=await call("project_state");await call("start_run",{"kind":"flow","revision":new["revision_token"]});flow=await done()
                compare=await call("compare_flow_runs",{"baseline_run_id":first_run,"field":"speed","revision":flow["revision_token"]})
                self.assertEqual(compare["cells"],192);self.assertAlmostEqual(compare["mean"],.05000482552902907)
                await call("compare_flow_runs",{"baseline_run_id":first_run,"field":"speed","revision":"stale"},error=True)
                self.assertEqual((await call("project_state"))["comparison"]["current"]["key"],compare["key"])
                print("MCP native workflow: 192 cells, native flow completed, stale revision rejected",flush=True)
                if not require_cad:
                    if not initial["cad_available"]:
                        before_cad=await call("project_state")
                        rejected=await call("build_sketch_extrusion",{"points_mm":[[0,0],[100,0],[100,80],[0,80]],"height_mm":50,"revision":flow["revision_token"]},error=True)
                        self.assertIn("Optional CadQuery/Gmsh worker unavailable",str(rejected))
                        unchanged=await call("project_state")
                        self.assertEqual(unchanged["revision_token"],flow["revision_token"])
                        self.assertEqual(unchanged["phase"],"done")
                        self.assertEqual(unchanged["cad"],before_cad["cad"])
                        print("MCP absent-CAD diagnostic verified; core run preserved",flush=True)
                    await call("configure_mesh_segments",{"axis":"y","segments":seg,"budget":20000,"revision":flow["revision_token"]})
                    st=await call("project_state");await call("start_run",{"kind":"mesh","revision":st["revision_token"]});segmesh=await done()
                    verified=await call("inspect_mesh_segments",{"axis":"y","revision":segmesh["revision_token"]});self.assertEqual(verified["native_cells"],768)
                    self.assertLess(verified["max_abs_coordinate_error_m"],1e-12)
                    await call("configure_mesh_segments",{"axis":"y","segments":[],"budget":20000,"revision":segmesh["revision_token"]})
                    self.assertNotIn("segments",(await call("project_state"))["case"]["mesh"]["generate"])
                    print("MCP native segmented coordinates verified",flush=True)
                    return
                await call("build_sketch_extrusion",{"points_mm":[[0,0],[100,0],[100,80],[0,80]],"height_mm":50,"revision":flow["revision_token"]})
                await done()
                cad=await call("project_state")
                stl=await call("audit_native_surface",{"variant":"fluid","revision":cad["revision_token"]})
                self.assertEqual(stl["native"]["result"]["report"]["triangles"],12);self.assertTrue(stl["native"]["result"]["clean"])
                self.assertAlmostEqual(stl["native"]["result"]["report"]["volume"],.0004)
                await call("audit_native_surface",{"variant":"wall","revision":cad["revision_token"]},error=True)
                await call("audit_native_surface",{"variant":"fluid","revision":"stale"},error=True)
                self.assertEqual((await call("project_state"))["revision_token"],cad["revision_token"])
                await call("generate_cad_mesh",{"element_size_mm":12,"revision":cad["revision_token"],"max_cells":100000,"local_box_bounds_mm":[150,200,0,20,0,20]},error=True)
                await call("generate_cad_mesh",{"element_size_mm":12,"revision":cad["revision_token"],"max_cells":100000,"local_box_bounds_mm":[25,75,20,60,10,40],"local_box_ratio":.4,"local_box_transition_mm":8})
                await done();region=await call("project_state")
                self.assertGreater(region["cad"]["mesh_region_stats"]["inside_cells"],0)
                self.assertEqual(region["cad"]["mesh_controls"]["max_cells"],100000)
                print("MCP local box native region verified",region["cad"]["mesh_region_stats"],flush=True)
                multi=[{"bounds_mm":[10,60,15,65,10,40],"ratio":.4,"transition_mm":8},{"bounds_mm":[40,90,15,65,10,40],"ratio":.55,"transition_mm":6}]
                multi_args={"element_size_mm":12,"revision":region["revision_token"],"max_cells":100000,"local_boxes":multi}
                await call("generate_cad_mesh",{**multi_args,"local_box_bounds_mm":[25,75,20,60,10,40]},error=True)
                await call("generate_cad_mesh",{**multi_args,"local_boxes":multi*2},error=True)
                await call("generate_cad_mesh",multi_args);await done();region=await call("project_state")
                self.assertEqual(region["cad"]["mesh_controls"]["local_boxes"],multi)
                self.assertGreater(region["cad"]["mesh_regions_stats"]["overlap_cells"],0)
                self.assertEqual(region["cad"]["mesh_regions_stats"]["total_cells"],region["cad"]["mesh_cells"])
                print("MCP multiple regions native union/overlap verified",region["cad"]["mesh_regions_stats"],flush=True)
                await call("compare_mesh_candidates",{"revision":region["revision_token"],"budget":100000})
                for _ in range(400):
                    q=await call("run_status")
                    if q["study"] and q["study"]["status"]!="running":break
                    await asyncio.sleep(.1)
                self.assertEqual(q["study"]["status"],"done",q["study"])
                self.assertEqual(len(q["study"]["result"]["candidates"]),3)
                self.assertEqual(q["revision_token"],region["revision_token"])
                await call("apply_recommended_mesh",{"study_id":"stale","candidate_id":"invalid","revision":region["revision_token"]},error=True)
                faces=await call("cad_planar_faces",{"revision":region["revision_token"]})
                top=next(f for f in faces["faces"] if f["planar"] and f["normal"][2]>.99)
                self.assertNotIn("preview",faces)
                dr=await call("list_face_sketch_drafts",{"revision":region["revision_token"]})
                self.assertEqual(dr["drafts"],[])
                save_args={"revision":region["revision_token"],"face_id":top["id"],"face_hash":faces["face_hash"],"operation":"join","sketch":{"mode":"circle","center":[0,0],"radius":10,"height":20,"snap":5,"points":[],"closed":True}}
                saved=(await call("save_face_sketch_draft",save_args))["record"]
                await call("save_face_sketch_draft",save_args,error=True)
                restore_args={"revision":region["revision_token"],"draft_id":saved["id"],"expected_version":saved["version"]}
                self.assertEqual((await call("restore_face_sketch_draft",restore_args))["record"],saved)
                self.assertEqual((await call("project_state"))["revision_token"],region["revision_token"])
                args={"face_id":top["id"],"face_hash":faces["face_hash"],"mode":"join","profile":{"shape":"circle_extrude","cx":0,"cy":0,"radius":10,"height":20},"revision":region["revision_token"]}
                await call("extrude_on_face",{**args,"face_hash":"stale"},error=True)
                await call("extrude_on_face",args);await done()
                joined=await call("project_state");self.assertAlmostEqual(joined["cad"]["volume_m3"],region["cad"]["volume_m3"]+3.141592653589793*100*20e-9,places=10)
                self.assertFalse(joined["cad"]["mesh_ready"])
                stale=await call("list_face_sketch_drafts",{"revision":joined["revision_token"]})
                self.assertFalse(stale["drafts"][0]["restorable"])
                await call("restore_face_sketch_draft",{**restore_args,"revision":joined["revision_token"]},error=True)
                await call("discard_face_sketch_draft",{**restore_args,"revision":joined["revision_token"]})
                self.assertEqual((await call("list_face_sketch_drafts",{"revision":joined["revision_token"]}))["drafts"],[])
                # Catalogue contains real OCC identities, not position-based guessed IDs.
                cat=await call("cad_edge_catalogue",{"revision":joined["revision_token"]})
                self.assertEqual(cat["edge_hash"],joined["cad"]["edge_hash"]);self.assertEqual(cat["status"],"ready")
                self.assertNotIn("points_m",cat["edges"][0]);self.assertEqual((await call("project_state"))["revision_token"],joined["revision_token"])
                edge=next(e for e in cat["edges"] if all(abs(x-y)<1e-5 for x,y in zip(e["center_mm"],[50,0,50])))
                self.assertAlmostEqual(edge["length_mm"],100,places=6)
                edge_args={"operation":"fillet","edge_ids":[edge["id"]],"amount_mm":2,"edge_hash":cat["edge_hash"],"revision":joined["revision_token"]}
                await call("apply_edge_feature",{**edge_args,"edge_hash":"0"*64},error=True)
                await call("apply_edge_feature",{**edge_args,"edge_ids":[edge["id"],edge["id"]]},error=True)
                await call("apply_edge_feature",{**edge_args,"amount_mm":0},error=True)
                self.assertEqual((await call("project_state"))["revision_token"],joined["revision_token"])
                await call("apply_edge_feature",edge_args);await done();fillet=await call("project_state")
                self.assertAlmostEqual(fillet["cad"]["volume_m3"],joined["cad"]["volume_m3"]-(1-3.141592653589793/4)*4*100e-9,places=10)
                await call("apply_edge_feature",{**edge_args,"revision":fillet["revision_token"]},error=True)
                cat2=await call("cad_edge_catalogue",{"revision":fillet["revision_token"]});self.assertNotEqual(cat2["edge_hash"],cat["edge_hash"])
                edge2=next(e for e in cat2["edges"] if all(abs(x-y)<1e-5 for x,y in zip(e["center_mm"],[50,80,50])))
                await call("apply_edge_feature",{"operation":"chamfer","amount_mm":2,"edge_ids":[edge2["id"]],"edge_hash":cat2["edge_hash"],"revision":fillet["revision_token"]});await done()
                chamfer=await call("project_state");self.assertAlmostEqual(chamfer["cad"]["volume_m3"],fillet["cad"]["volume_m3"]-.5*4*100e-9,places=10)
                print("MCP exact native edge catalogue, stale rejection, fillet and chamfer analytic volumes verified",flush=True)
                sweep_args={"points_mm":[[0,0],[140,0],[140,120],[300,120]],"diameter_mm":24,"bend_radius_mm":35,"wall_thickness_mm":3,"revision":chamfer["revision_token"]}
                await call("build_pipe_sweep",{**sweep_args,"bend_radius_mm":300},error=True)
                await call("build_pipe_sweep",sweep_args);await done();pipe=await call("project_state")
                self.assertAlmostEqual(pipe["cad"]["volume_m3"],3.141592653589793*144*(420-140+35*3.141592653589793)*1e-9,places=10)
                self.assertAlmostEqual(pipe["cad"]["wall_volume_m3"],3.141592653589793*(225-144)*(420-140+35*3.141592653589793)*1e-9,places=10);self.assertTrue(pipe["cad"]["wall_available"]);self.assertTrue(pipe["cad"]["sweep_caps_suggested"]);self.assertFalse(pipe["cad"]["draft_confirmed"])
                self.assertEqual(list(pipe["cad"]["draft_assignments"].values()).count("inlet"),1)
                print("MCP actual rounded pipe sweep volume and cap suggestions verified",flush=True)
                stations=[{"z_mm":0,"cx_mm":0,"cy_mm":0,"radius_mm":20},{"z_mm":80,"cx_mm":12,"cy_mm":-6,"radius_mm":32},{"z_mm":200,"cx_mm":-15,"cy_mm":15,"radius_mm":15}]
                await call("build_station_loft",{"profile_type":"circle","stations":stations,"revision":pipe["revision_token"]});await done();loft=await call("project_state")
                ideal=3.141592653589793/3*(80*(20**2+20*32+32**2)+120*(32**2+32*15+15**2))*1e-9
                self.assertAlmostEqual(loft["cad"]["volume_m3"],ideal,places=9);self.assertTrue(loft["cad"]["loft_caps_suggested"]);self.assertFalse(loft["cad"]["draft_confirmed"])
                print("MCP actual multi-station ruled loft analytic volume and caps verified",flush=True)
                gf=await call("cad_mesh_face_catalogue",{"revision":loft["revision_token"]});self.assertEqual(gf["geometry_hash"],loft["cad"]["geometry_hash"]);self.assertIn("Gmsh",gf["basis"])
                face=next(f["id"] for f in gf["faces"] if f["group"]=="inlet");rule={"geometry_hash":gf["geometry_hash"],"face_ids":[face],"ratio":.5,"distance_mm":12}
                named={k:v+"_demo" for k,v in loft["cad"]["draft_assignments"].items()}
                await call("assign_cad_boundaries",{"revision":loft["revision_token"],"assignments":named,"fluid_confirmed":False},error=True)
                await call("assign_cad_boundaries",{"revision":loft["revision_token"],"assignments":named,"fluid_confirmed":True});mapped=await call("project_state");self.assertEqual(mapped["cad"]["draft_assignments"],named)
                mesh_args={"element_size_mm":12,"max_cells":100000,"assignments":named,"fluid_confirmed":True,"revision":mapped["revision_token"],"local_faces":rule,"local_group":"inlet_demo"}

                await call("generate_cad_mesh",{**mesh_args,"local_faces":{**rule,"geometry_hash":"0"*64}},error=True)
                await call("generate_cad_mesh",mesh_args);await done();fm=await call("project_state");self.assertEqual(fm["cad"]["mesh_controls"]["local_faces"],rule);self.assertGreater(fm["cad"]["mesh_face_stats"]["selected_triangles"],0);self.assertEqual(fm["cad"]["mesh_controls"]["local_group"],"inlet_demo");self.assertEqual(set(fm["cad"]["boundaries"]),set(named.values()))
                print("MCP actual selected Gmsh face mesh and triangle stats verified",flush=True)
                mixed=[{"profile_type":"circle","z_mm":0,"cx_mm":0,"cy_mm":0,"radius_mm":25},{"profile_type":"rectangle","z_mm":100,"cx_mm":0,"cy_mm":0,"width_mm":60,"depth_mm":40}]
                await call("build_station_loft",{"profile_type":"mixed","stations":mixed,"revision":fm["revision_token"]});await done();mixed_state=await call("project_state")
                self.assertTrue(mixed_state["cad"]["loft_caps_suggested"]);self.assertAlmostEqual(mixed_state["cad"]["volume_m3"],220476.2066295462e-9,places=10)
                print("MCP actual circle-rectangle mixed loft verified",flush=True)
                ellipse=[{"z_mm":0,"cx_mm":0,"cy_mm":0,"radius_u_mm":30,"radius_v_mm":15},{"z_mm":100,"cx_mm":10,"cy_mm":-5,"radius_u_mm":15,"radius_v_mm":30}]
                await call("build_station_loft",{"profile_type":"ellipse","stations":ellipse,"revision":mixed_state["revision_token"]});await done();ell=await call("project_state")
                self.assertAlmostEqual(ell["cad"]["volume_m3"],153152.6418625024e-9,places=10);self.assertTrue(ell["cad"]["loft_caps_suggested"]);print("MCP actual aspect-flipped elliptic stations verified",flush=True)
                await call("build_sketch_extrusion",{"revision":ell["revision_token"],"points_mm":[[-50,-40],[50,-40],[50,40],[-50,40]],"height_mm":100,"holes":[{"x":-25,"y":0,"radius":8}],"polygon_holes":[[[0,-20],[20,-20],[20,0],[0,0]],[[20,10],[35,10],[35,30],[20,25]]]});await done();polyholes=await call("project_state")
                self.assertAlmostEqual(polyholes["cad"]["volume_m3"],0.0007136438070170254,places=10)
                self.assertEqual(len(polyholes["cad"]["parameters"]["polygon_holes"]),2)
                print("MCP actual independent polygon inner loops plus circular hole verified",flush=True)
                await call("build_sketch_extrusion",{"revision":polyholes["revision_token"],"points_mm":[[-40,-30],[40,-30],[40,30],[-40,30]],"height_mm":100,"corner_features":[{"vertex":0,"kind":"fillet","size_mm":5},{"vertex":2,"kind":"chamfer","size_mm":8}]});await done();rounded=await call("project_state")
                self.assertEqual(rounded["cad"]["parameters"]["shape"],"polygon_corner_extrude");self.assertAlmostEqual(rounded["cad"]["volume_m3"],.0004762634954084936,places=10)
                print("MCP actual tangent corner extrude verified",flush=True)
                await call("apply_position_feature",{"operation":"translate","parameters":{"offset_mm":[0,0,0]},"revision":rounded["revision_token"]},error=True)
                await call("apply_position_feature",{"operation":"translate","parameters":{"offset_mm":[10,20,30]},"revision":rounded["revision_token"]});await done();moved=await call("project_state")
                self.assertAlmostEqual(moved["cad"]["volume_m3"],rounded["cad"]["volume_m3"],places=12)
                await call("apply_position_feature",{"operation":"rotate","parameters":{"axis_vector":[0,0,1],"pivot_mm":[0,0,0],"angle_deg":90},"revision":moved["revision_token"]});await done();rotated=await call("project_state")
                self.assertAlmostEqual(rotated["cad"]["volume_m3"],rounded["cad"]["volume_m3"],places=12)
                self.assertLess(rotated["cad"]["rigid_transform"]["volume_relative_error"],1e-9)
                print("MCP actual rigid translation plus rotation verified",flush=True)
                await call("mirror_cad_solid",{"revision":rotated["revision_token"],"normal":[0,0,0],"point_mm":[0,0,0],"mode":"replace"},error=True)
                await call("mirror_cad_solid",{"revision":rotated["revision_token"],"normal":[1,1,0],"point_mm":[0,0,0],"mode":"replace"});await done();mirrored=await call("project_state")
                self.assertAlmostEqual(mirrored["cad"]["volume_m3"],rotated["cad"]["volume_m3"],places=12);self.assertEqual(mirrored["cad"]["operation"],"mirror")
                self.assertLess(math.dist(mirrored["cad"]["mirror_proof"]["expected_mirror_center_mm"],mirrored["cad"]["mirror_proof"]["actual_mirror_center_mm"]),1e-5)

                await call("build_sketch_extrusion",{"revision":mirrored["revision_token"],"points_mm":[[-50,-50],[50,-50],[50,50],[-50,50]],"height_mm":20});await done();plate=await call("project_state")
                bore={"revision":plate["revision_token"],"center_mm":[0,0,10],"axis_vector":[0,0,1],"radial_vector":[1,0,0],"pitch_radius_mm":30,"hole_radius_mm":4,"count":6,"sweep_deg":360}
                await call("circular_hole_pattern",{**bore,"sweep_deg":10},error=True)
                await call("circular_hole_pattern",bore);await done();patterned=await call("project_state")
                self.assertEqual(len(patterned["cad"]["circular_pattern"]["holes"]),6);self.assertAlmostEqual(patterned["cad"]["circular_pattern"]["removed_mm3"],6*math.pi*16*20,places=5)
                await call("build_sketch_extrusion",{"revision":patterned["revision_token"],"points_mm":[[0,0],[100,0],[100,80],[0,80]],"height_mm":60});await done();envelope=await call("project_state")
                native_faces=await call("cad_planar_faces",{"revision":envelope["revision_token"]});ids=[f["id"] for f in native_faces["faces"] if abs(f["center_mm"][0])<1e-6 or abs(f["center_mm"][0]-100)<1e-6]
                args={"revision":envelope["revision_token"],"face_hash":native_faces["face_hash"],"face_ids":ids,"thickness_mm":5}
                await call("build_shell_cavity",{**args,"face_hash":"0"*64},error=True)
                await call("build_shell_cavity",args);await done();shell=await call("project_state")
                self.assertAlmostEqual(shell["cad"]["volume_m3"],.00035,places=12);self.assertAlmostEqual(shell["cad"]["wall_volume_m3"],.00013,places=12)
                self.assertEqual(shell["cad"]["shell_cavity"]["overlap_volume_mm3"],0)
                print("MCP native shell cavity material partition verified",flush=True)


        with tempfile.TemporaryDirectory() as tmp:
            srv=ThreadingHTTPServer(("127.0.0.1",0),Handler)
            srv.instance_id="test-instance"
            srv.app=Workbench(tmp,find_solver())
            Path(tmp,".suite-instance.json").write_text(json.dumps({"port":srv.server_port,"id":srv.instance_id}),encoding="utf8")
            thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
            try:
                asyncio.run(workflow(tmp))
            finally:
                srv.shutdown();srv.server_close();thread.join()

if __name__=="__main__":unittest.main()
