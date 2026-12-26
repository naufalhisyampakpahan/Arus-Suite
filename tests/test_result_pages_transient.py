import json,subprocess,tempfile,time,unittest
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver,ROOT
class TransientPages(unittest.TestCase):
 def test_actual_steps(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as scratch:
   w=Workbench(t,find_solver());w.project.case.write_bytes((ROOT/'examples/heated-transient.toml').read_bytes());w.start('flow',2)
   for _ in range(600):
    if w.phase!='running':break
    time.sleep(.05)
   self.assertEqual(w.phase,'done');self.assertEqual(w.result['solves'][-1]['transient']['last_step'],8)
   a=w.native_result_page({});self.assertIn('step',a['record_types'])
   for name in ('balance','history','heat','forces','record'):
    q={'series':name,'limit':3}
    if name=='record':q['types']=['step']
    rows=[]
    while True:
     page=w.native_result_page({**q,'source_sha256':a['source_sha256']})['native']
     native=subprocess.run([str(w.exe),'call','result.page','--input','-','--read-root',str(w.out),'--write-root',scratch,'--json','--quiet'],input=json.dumps({'dir':str(w.out),**q}),capture_output=True,text=True,check=True)
     self.assertEqual(page,json.loads(native.stdout));r=page['result'];self.assertEqual(r['first'],len(rows));rows+=r['rows']
     self.assertEqual(r['total'],8)
     if r['next_cursor'] is None:break
     q['cursor']=r['next_cursor']
    self.assertEqual(len(rows),8)
   self.assertEqual(list(Path(scratch).iterdir()),[])
