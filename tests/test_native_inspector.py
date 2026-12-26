import hashlib,json,os,subprocess,tempfile,tomllib,unittest
from pathlib import Path
from arus.core import find_solver
from arus.native_inspector import engine_inventory,diagnostic_codes,resolve_case,compare_toml,_envelope
from arus.server import Workbench
class NativeInspectorTests(unittest.TestCase):
 def setUp(self):self.exe=find_solver()
 def cli(self,*args,input=None):
  r=subprocess.run([str(self.exe),*args],input=input,encoding="utf-8",capture_output=True,check=True)
  return json.loads(r.stdout)
 def test_native_inventory_and_registry(self):
  result=engine_inventory(self.exe)
  self.assertEqual(result["info"],self.cli("info","--json","--quiet"))
  self.assertEqual(result["kernel_backends"],self.cli("call","system.backends","--json","--quiet")["result"]["backends"])
  self.assertEqual(result["flow_backends"],result["info"]["flow_backends"])
  codes=diagnostic_codes(self.exe)
  self.assertEqual(codes,self.cli("diag","codes","--json","--quiet"))
  self.assertGreater(len(codes["codes"]),300)
  self.assertEqual(next(c for c in codes["codes"] if c["code"]=="CASE001")["severity"],"error")
 def test_resolve_defaults_overrides_without_mutation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,self.exe);case=w.project.case
   def fingerprint():return {str(f.relative_to(w.project.folder)):hashlib.sha256(f.read_bytes()).hexdigest() for f in w.project.folder.rglob("*") if f.is_file()}
   before=fingerprint();rev=w.revision()
   expected=self.cli("call","case.resolve","--input","-","--read-root",str(w.project.folder),"--write-root",t,"--json","--quiet",input=json.dumps({"case":str(case),"threads":2,"max_iterations":120}))
   result=resolve_case(self.exe,case,w.project.folder,{"threads":2,"max_iterations":120})
   self.assertEqual(result["native"],expected)
   self.assertEqual(result["case_sha256"],hashlib.sha256(case.read_bytes()).hexdigest())
   changes={tuple(r["path"]):r for r in result["comparison"]}
   self.assertEqual(changes[("run","threads")]["after"],"2")
   self.assertEqual(changes[("solver","max_iterations")]["after"],"120")
   self.assertIn(changes[("solver","pressure_gradient")]["status"],("added","unchanged"))
   self.assertEqual(w.revision(),rev);self.assertEqual(fingerprint(),before)
   self.assertIn("case_format",result["native"]["result"]["toml"])
   # Independent genuinely solved channel with the same CLI options. Verify the
   # effective preview agrees with the run's native persisted resolved TOML.
   out=Path(t)/"independent-flow";out.mkdir()
   self.cli("flow",str(case),"--threads","2","--max-iterations","120","--out",str(out),"--read-root",str(w.project.folder),"--write-root",str(out),"--json","--quiet")
   self.assertEqual(tomllib.loads(result["native"]["result"]["toml"]),tomllib.loads((out/"case.resolved.toml").read_text()))
   solve=json.loads((out/"result.json").read_text())["solves"][-1];self.assertTrue(solve["converged"]);self.assertEqual(solve["cells"],1536)
   self.assertEqual(w.revision(),rev);self.assertEqual(fingerprint(),before)
   # Comparison paths preserve dotted key identity, and numeric normalization is not an artificial change.
   rows={tuple(r["path"]):r for r in compare_toml('x=1\n"a.b"=true\n','x=1.0\n[a]\nb=true\n')}
   self.assertEqual(rows[("x",)]["status"],"unchanged")
   self.assertEqual(rows[("a.b",)]["status"],"removed");self.assertEqual(rows[("a","b")]["status"],"added")

 def test_native_failure_and_guards(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);bad=root/"bad.toml";bad.write_text("[mesh\n")
   journal=root/"journal.jsonl"
   old=os.environ.get("FOEHN_JOURNAL");os.environ["FOEHN_JOURNAL"]=str(journal)
   try:
    result=resolve_case(self.exe,bad,root,{})
    self.assertEqual(result["native"]["status"],"error")
    self.assertEqual(result["native"]["diagnostics"][0]["code"],"CASE001")
    self.assertEqual(result["comparison"],[])
    self.assertFalse(journal.exists())
    with self.assertRaises(ValueError):_envelope(json.dumps({**result["native"],"tool":"flow.run"}),"case.resolve",1)
    with self.assertRaises(ValueError):_envelope(json.dumps(result["native"]),"case.resolve",0)

    for d in [{"threads":False},{"threads":0},{"threads":1000},{"max_iterations":0},{"max_iterations":2.5},{"case":"/etc/passwd"},{"set":["output.directory=\"/tmp\""]},{"out":"/tmp"}]:
     with self.subTest(d=d), self.assertRaises(ValueError):resolve_case(self.exe,bad,root,d)
    with self.assertRaises(ValueError):resolve_case(self.exe,Path(__file__),root,{})
   finally:
    if old is None:os.environ.pop("FOEHN_JOURNAL",None)
    else:os.environ["FOEHN_JOURNAL"]=old
