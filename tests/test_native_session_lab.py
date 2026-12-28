"""Native sequential journal lifecycle status/diagnostic verification."""
import hashlib,json,tempfile,unittest,subprocess
from pathlib import Path
from arus.core import find_solver
from arus.server import Workbench
from arus.native_session_lab import run,build
D={"preset":"steady","batch_steps":3}
class NativeSessionLab(unittest.TestCase):
 def test_native_six_configurations_and_direct_cli_replay(self):
  exe=find_solver()
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,exe);rev=w.revision();old=w.project.case.read_bytes()
   for preset in ["steady","thermal_transient"]:
    for steps in [1,3,5]:
     r=w.native_session_lab({"preset":preset,"batch_steps":steps});self.assertEqual(r["verified_calls"],16);self.assertEqual(r["expected_rejections"],3);self.assertEqual(r["different"],0);self.assertEqual([x["diagnostic"]["code"] for x in r["calls"] if x["diagnostic"]],["SES003","SES004","SES002"]);self.assertEqual(len({x["tool"] for x in r["calls"]}),9);self.assertEqual(hashlib.sha256(r["case_toml"].encode()).hexdigest(),r["case_sha256"]);self.assertEqual(hashlib.sha256(r["journal_jsonl"].encode()).hexdigest(),r["journal_sha256"])
   r=w.native_session_lab(D)
   with tempfile.TemporaryDirectory() as td:
    p=Path(td).resolve();out=p/"out";out.mkdir();(p/"session-case.toml").write_text(r["case_toml"]);script=p/"session-script.jsonl";script.write_text(r["journal_jsonl"])
    res=subprocess.run([str(exe),"run","--script",str(script),"--json","--quiet","--read-root",str(p),"--write-root",str(out)],cwd=p,capture_output=True,text=True,check=True,timeout=15);native=json.loads(res.stdout);self.assertEqual(native["different"],0);self.assertEqual(native["replayed"],16);self.assertEqual([(q["tool"],q["status"],(q["diagnostic"] or {}).get("code")) for q in native["calls"]],[(q["tool"],q["actual"],(q["diagnostic"] or {}).get("code")) for q in r["calls"]])
   self.assertEqual(w.revision(),rev);self.assertEqual(w.project.case.read_bytes(),old)
   print('NATIVE SESSION lifecycle 6 configurations, 16 calls each with 3 expected diagnostic guards; exact direct CLI status parity',flush=True)
 def test_guard_scope(self):
  for d in [{**D,"preset":"custom"},{**D,"batch_steps":100},{**D,"batch_steps":True},{**D,"path":"user.jsonl"}]:
   with self.assertRaises(ValueError):build(d)
  with self.assertRaisesRegex(ValueError,"256 MiB"):run(find_solver(),D,255)
