"""End-to-end optional MCP test using real stdio client and the pinned solver."""
import asyncio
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

    def test_real_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def workflow(workspace):
            params = StdioServerParameters(command=sys.executable,
                args=["-m","arus.mcp_server","--data",workspace], env=dict(os.environ))
            async with stdio_client(params) as (r,w), ClientSession(r,w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                self.assertEqual(len(tools),36)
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
                inv=await call("native_engine_inventory")
                self.assertEqual(inv["flow_backends"],inv["info"]["flow_backends"])
                codes=await call("native_diagnostic_codes")
                self.assertGreater(len(codes["codes"]),300)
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
                await call("start_run",{"kind":"flow","revision":mesh["revision_token"]})
                flow=await done()
                self.assertEqual(flow["pipeline"]["post"]["state"],"ready")
                self.assertTrue(flow["summary"]["solves"][-1]["converged"])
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
                print("MCP native workflow: 192 cells, native flow completed, stale revision rejected",flush=True)
                await call("build_sketch_extrusion",{"points_mm":[[0,0],[100,0],[100,80],[0,80]],"height_mm":50,"revision":flow["revision_token"]})
                await done()
                cad=await call("project_state")
                await call("generate_cad_mesh",{"element_size_mm":12,"revision":cad["revision_token"],"max_cells":100000,"local_box_bounds_mm":[150,200,0,20,0,20]},error=True)
                await call("generate_cad_mesh",{"element_size_mm":12,"revision":cad["revision_token"],"max_cells":100000,"local_box_bounds_mm":[25,75,20,60,10,40],"local_box_ratio":.4,"local_box_transition_mm":8})
                await done();region=await call("project_state")
                self.assertGreater(region["cad"]["mesh_region_stats"]["inside_cells"],0)
                self.assertEqual(region["cad"]["mesh_controls"]["max_cells"],100000)
                print("MCP local box native region verified",region["cad"]["mesh_region_stats"],flush=True)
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
