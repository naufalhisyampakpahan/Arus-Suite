"""Actual native estimate contract, read-only identity, budget and support boundaries."""
import hashlib,json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from arus.core import find_solver,ROOT
from arus.server import Workbench
from arus.native_inspector import estimate_case,_validate_estimate
class NativeEstimateTests(unittest.TestCase):
 def setUp(self):self.exe=find_solver()
 def call(self,case,root,args,out):
  p=subprocess.run([str(self.exe),"call","case.estimate","--input","-","--read-root",str(root),"--write-root",str(out),"--json","--quiet"],input=json.dumps({"case":str(case),**args}),capture_output=True,text=True)
  return json.loads(p.stdout)
 def test_steady_native_parity_and_actual_solve(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,self.exe);case=w.project.case;root=w.project.folder;before=w.revision()
   def fingerprint():return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
   files=fingerprint();out=Path(t)/"independent";out.mkdir()
   args={"threads":2,"max_iterations":120}
   a=w.estimate_input(args);n=a["native"];r=n["result"]
   self.assertEqual(n,self.call(case,root,args,out));self.assertEqual(r["cells"],1536);self.assertEqual(r["steps"],[120]);self.assertTrue(r["steps_approximate"])
   self.assertEqual(r["device_memory"],0);self.assertGreater(r["host_memory"],0);self.assertIsNone(r["wall_time"]);self.assertIn("RUN012",r["wall_time_basis"])
   self.assertEqual(a["revision_token"],before);self.assertEqual(w.revision(),before);self.assertEqual(fingerprint(),files);self.assertEqual(list(out.iterdir()),[])
   p=subprocess.run([str(self.exe),"flow",str(case),"--threads","2","--max-iterations","120","--out",str(out),"--read-root",str(root),"--write-root",str(out),"--json","--quiet"],capture_output=True,text=True,check=True)
   s=json.loads((out/"result.json").read_text())["solves"][-1]
   self.assertEqual(s["cells"],r["cells"]);self.assertTrue(s["converged"]);self.assertLessEqual(s["iterations"],r["steps"][0])
   self.assertGreater(sum(f.stat().st_size for f in out.rglob("*") if f.is_file()),0)
   self.assertEqual(fingerprint(),files)
 def test_transient_and_imported(self):
  root=ROOT/"examples"
  with tempfile.TemporaryDirectory() as t:
   for f,steps,approx,cells in [("heated-transient.toml",[8],False,1536),("elbow/case.toml",[1000],True,7056),("mrf-couette.toml",[3000],True,576)]:
    with self.subTest(f=f):
     case=root/f;a=estimate_case(self.exe,case,root,{})
     self.assertEqual(a["native"],self.call(case,root,{},Path(t)))
     r=a["native"]["result"];self.assertEqual(r["steps"],steps);self.assertEqual(r["steps_approximate"],approx);self.assertEqual(r["cells"],cells)
     self.assertEqual(a["run_kind"],"steady" if approx else "transient")
     self.assertEqual(a["mesh_sha256"] is not None,f.startswith("elbow"))
     if not approx:self.assertIsNone(r.get("iteration_budget"));self.assertGreater(len(r["outputs"]),1)
 def test_native_sweep_and_iteration_limit_precedence(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);case=root/"sweep.toml";out=root/"out";out.mkdir()
   base=(ROOT/"examples/channel.toml").read_text().replace("24, 8, 8","4, 2, 2")
   options={"threads":2,"max_iterations":120}
   case.write_text(base+"\n[verification]\nlevels=[0,1,2]\n")
   a=estimate_case(self.exe,case,root,options);r=a["native"]["result"]
   self.assertEqual(a["native"],self.call(case,root,options,out))
   self.assertEqual(r["level_cells"],[16,128,1024]);self.assertEqual(r["steps"],[120,120,120]);self.assertEqual(a["preview_cell_bound"],1024)
   case.write_text(base+"\n[run.limits]\nmax_iterations=80\n")
   a=estimate_case(self.exe,case,root,options);r=a["native"]["result"]
   self.assertEqual(a["native"],self.call(case,root,options,out))
   self.assertEqual(r["steps"],[80]);self.assertEqual(r["iteration_budget"]["source"],"run.limits.max_iterations")
   case.write_text(base.replace("4, 2, 2","8, 8, 8")+"\n[verification]\nlevels=[0,4]\n")
   with self.assertRaisesRegex(ValueError,"250,000"):estimate_case(self.exe,case,root,options)
 def test_guard_and_native_failure(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,self.exe);case=w.project.case;raw=case.read_text()
   case.write_text(raw.replace("24, 8, 8","512, 512, 512"))
   with self.assertRaisesRegex(ValueError,"250,000"):w.estimate_input({})
   case.write_text(raw+"\n[unknown_root]\nunsupported=1\n")
   a=w.estimate_input({});self.assertEqual(a["native"]["status"],"error");self.assertEqual(a["native"]["diagnostics"][0]["code"],"CASE002")
   case.write_text(raw)
   for opts in ({"threads":0},{"max_iterations":False},{"path":"/etc/passwd"},{"set":[]},{"levels":[5]}):
    with self.subTest(opts=opts),self.assertRaises(ValueError):w.estimate_input(opts)
   w.phase="running"
   with self.assertRaisesRegex(ValueError,"current run"):w.estimate_input({})
   w.phase="idle";a=w.estimate_input({});r=a["native"]["result"]
   for broken in ({**r,"host_memory":-1},{**r,"steps":[1,2]},{**r,"wall_time":float("nan")},{**r,"cells":0},{**r,"outputs":[{"name":"bad","count":-1,"bytes":1}]}):
    with self.assertRaises(ValueError):_validate_estimate(broken)
