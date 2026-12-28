"""Exact native water Mie table, actual grid semantics and read-only scope."""
import hashlib,json,math,random,subprocess,tempfile,unittest
from pathlib import Path
from arus.core import find_solver
from arus.server import Workbench
from arus.native_mie_lab import run,options
D={'radius_min_um':.1,'radius_max_um':10,'points_per_decade':3,'temperature_min_k':300,'temperature_max_k':600,'temperature_step_k':150}
class NativeMie(unittest.TestCase):
 def test_actual_native_file_and_random_grids(self):
  exe=find_solver()
  with tempfile.TemporaryDirectory() as root:
   w=Workbench(root,exe);rev=w.revision();case=w.project.case.read_bytes();r=w.native_mie(D);d=r['native_table'];self.assertEqual(len(d['radius']),7);self.assertEqual(d['temperature'],[300.,450.,600.]);self.assertEqual(r['native_tool'],'radiation.mie');self.assertEqual(r['native_table_sha256'],hashlib.sha256(r['native_table_json'].encode()).hexdigest());self.assertEqual(json.loads(r['native_table_json']),d);self.assertAlmostEqual(d['q_abs'][0][0],.01982046343554957,places=12);self.assertAlmostEqual(d['q_ext_visible'][-1],2.0756858271701653,places=12)
   with tempfile.TemporaryDirectory() as td:
    p=Path(td).resolve();out=p/'table.json';payload={'output':str(out),'material':'water','radii':[1e-7,1e-5,3],'temperatures':[300,600,150]};subprocess.run([str(exe),'call','radiation.mie','--input','-','--json','--quiet','--read-root',str(p),'--write-root',str(p)],input=json.dumps(payload),text=True,capture_output=True,check=True,timeout=20);self.assertEqual(out.read_bytes(),r['native_table_json'].encode())
   self.assertEqual(rev,w.revision());self.assertEqual(case,w.project.case.read_bytes())
   # Native radius grid rounds upwards; radiation temperature grid nearest interval.
   q={**D,'radius_min_um':.2,'radius_max_um':8,'points_per_decade':7,'temperature_max_k':700};a=w.native_mie(q)['native_table'];self.assertGreater(a['radius'][-1],8e-6);self.assertEqual(a['temperature'][-1],750.)
   q={**D,'temperature_max_k':751,'temperature_step_k':83};b=w.native_mie(q)['native_table'];self.assertEqual(b['temperature'][-1],715.)
   rng=random.Random(27);valid=0;invalid=0
   for _ in range(100):
    q={'radius_min_um':10**rng.uniform(-2,0),'radius_max_um':10**rng.uniform(.1,1.8),'points_per_decade':rng.randint(2,12),'temperature_min_k':rng.randint(200,500),'temperature_max_k':rng.randint(600,2000),'temperature_step_k':rng.randint(50,500)}
    try:options(q)
    except ValueError:invalid+=1;continue
    a=run(exe,q,2048)['native_table'];self.assertTrue(all(0<=x for col in a['q_abs'] for x in col));self.assertTrue(all(-1<=x<=1 for col in a['g'] for x in col));valid+=1
   self.assertEqual(valid+invalid,100);self.assertGreater(valid,95);print('NATIVE MIE GRID MATRIX',valid,invalid,'exact default table SHA',r['native_table_sha256'],flush=True)
 def test_guard_grid_and_idle(self):
  for q in [{**D,'path':'bad'},{**D,'radius_min_um':0},{**D,'radius_min_um':10},{**D,'radius_max_um':101},{**D,'points_per_decade':True},{**D,'temperature_max_k':310},{**D,'radius_min_um':.01,'radius_max_um':100,'points_per_decade':12,'temperature_min_k':200,'temperature_max_k':2500,'temperature_step_k':50},{**D,'temperature_min_k':200,'temperature_max_k':2499,'temperature_step_k':500}]:
   with self.subTest(q=q),self.assertRaises(ValueError):options(q)
  with self.assertRaisesRegex(ValueError,'128 MiB'):run(find_solver(),D,127)
