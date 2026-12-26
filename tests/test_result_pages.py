import csv,hashlib,json,os,subprocess,tempfile,time,unittest
from pathlib import Path
from arus.core import find_solver
from arus.server import Workbench
from arus.result_pages import fingerprint,_safe_values
class ResultPages(unittest.TestCase):
 def run_flow(self,w,iterations=None):
  if iterations:w.edit({"action":"solve","iterations":iterations,"tolerance":1e-8})
  w.start("flow",2)
  for _ in range(600):
   if w.phase!="running":break
   time.sleep(.05)
  self.assertIn(w.phase,("done","diagnostic"),list(w.logs))
 def direct(self,w,query):
  with tempfile.TemporaryDirectory() as t:
   p=subprocess.run([str(w.exe),"call","result.page","--input","-","--read-root",str(w.out),"--write-root",t,"--json","--quiet"],input=json.dumps({"dir":str(w.out),**query}),capture_output=True,text=True,check=True)
   self.assertEqual(list(Path(t).iterdir()),[])
   return json.loads(p.stdout)
 def test_native_parity_all_series_and_filters(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());self.run_flow(w);self.assertEqual(w.phase,"done")
   r=w.native_result_page({});self.assertEqual(r["native"],self.direct(w,{}))
   source=r["source_sha256"];before=w.revision()
   files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in w.out.iterdir() if p.is_file()}
   self.assertIn("iteration",r["record_types"])
   for a in r["available"]:
    with self.subTest(series=a["name"]):
     series=a["name"];q={"series":series,"limit":17};rows=[]
     while True:
      p=w.native_result_page({**q,"source_sha256":source});n=p["native"]
      self.assertEqual(n,self.direct(w,q));data=n["result"];self.assertEqual(data["first"],len(rows))
      rows.extend(data["rows"])
      if data["next_cursor"] is None:break
      q["cursor"]=data["next_cursor"]
     self.assertEqual(len(rows),a["rows"])
     if series=="record":
      self.assertEqual(rows,[json.loads(line) for line in (w.out/a["file"]).read_text().splitlines()])
     else:
      raw=list(csv.reader(line for line in (w.out/a["file"]).read_text().splitlines() if line and not line.startswith("#")));self.assertEqual(raw[0],a["columns"])
      def value(v):
       try:return float(v)
       except ValueError:return v
      self.assertEqual(rows,[[value(v) for v in row] for row in raw[1:]])
   q={"series":"record","limit":2,"types":["iteration"]};p=w.native_result_page({**q,"source_sha256":source})
   self.assertEqual(p["native"],self.direct(w,q));self.assertEqual(p["native"]["result"]["total"],29)
   self.assertEqual(w.revision(),before);self.assertEqual(files,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in w.out.iterdir() if p.is_file()})
 def test_guards_diagnostic_history_and_source_edit(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   with self.assertRaises(ValueError):w.native_result_page({})
   self.run_flow(w,1);self.assertEqual(w.phase,"diagnostic")
   a=w.native_result_page({});source=a["source_sha256"];self.assertEqual(a["run_status"],"diagnostic")
   q={"series":"residuals","source_sha256":source}
   for bad in ({"dir":"/etc"},{"series":"../secret"},{**q,"cursor":"balance:1"},{**q,"cursor":"residuals:999"},{**q,"limit":201},{**q,"limit":True},{**q,"types":["iteration"]},{"series":"record","source_sha256":source,"types":["invented"]},{"series":"residuals"},{"source_sha256":"old"}):
    with self.subTest(bad=bad),self.assertRaises(ValueError):w.native_result_page(bad)
   p=w.out/"residuals.csv";raw=p.read_bytes();p.write_bytes(raw+b"\n")
   with self.assertRaisesRegex(ValueError,"sources changed"):w.native_result_page(q)
   p.write_bytes(raw);self.assertEqual(w.native_result_page(q)["native"]["status"],"finished")
   if os.name!="nt":
    link=w.out/"unsafe.csv";link.symlink_to(p)
    with self.assertRaisesRegex(ValueError,"regular local file"):w.native_result_page({})
    link.unlink()
   p=w.out/"large.csv";p.touch();os.truncate(p,17*1024**2)
   with self.assertRaisesRegex(ValueError,"16 MiB"):w.native_result_page({})
   p.unlink()
   with self.assertRaisesRegex(ValueError,"exact browser range"):_safe_values([{"x":2**53}])
   with self.assertRaisesRegex(ValueError,"nonfinite"):_safe_values([[float("inf")]])
   _safe_values([{"x":2**53-1,"s":"","n":None,"f":1e-300}])
   raw=w.project.case.read_bytes();w.project.case.write_bytes(raw+b"\n# modified\n")
   with self.assertRaisesRegex(ValueError,"different case"):w.native_result_page({})
   w.project.case.write_bytes(raw);w.phase="running"
   with self.assertRaisesRegex(ValueError,"current run"):w.native_result_page({})
