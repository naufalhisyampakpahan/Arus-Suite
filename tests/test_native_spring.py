"""Native isolated spring curves and exact original CSV; educational closed forms."""
import hashlib,math,random,tempfile,unittest
from arus.server import Workbench
from arus.core import find_solver
from arus.native_spring_lab import run,normalize
D={'law':'linear','k1_n_m':1000,'k2_n_m':2500,'preload_n':10,'travel_mm':40,'knee_mm':20,'points':5}
class NativeSpring(unittest.TestCase):
 def test_native_laws_and_randomized_parity(self):
  exe=find_solver()
  with tempfile.TemporaryDirectory() as root:
   w=Workbench(root,exe);rev=w.revision();case=w.project.case.read_bytes()
   for law,pre,final,k in [('linear',10,50,1000),('progressive',10,80,2500),('series',0,28.57142857142857,714.2857142857143),('parallel',0,140,3500)]:
    r=w.native_spring({**D,'law':law,'preload_n':pre});n=r['native'];self.assertEqual(r['native_tool'],'body.springcurve');self.assertAlmostEqual(n['points'][-1]['force'],final,places=7);self.assertAlmostEqual(n['points'][-1]['stiffness'],k,places=4);self.assertLess(r['max_force_error_n'],1e-7);self.assertEqual(hashlib.sha256(r['native_csv'].encode()).hexdigest(),r['native_csv_sha256'])
   a=w.native_spring({**D,'law':'progressive'});self.assertAlmostEqual(a['native']['points'][2]['stiffness'],1750,places=4);self.assertTrue(a['theory'][2]['near_knee']);self.assertEqual(rev,w.revision());self.assertEqual(case,w.project.case.read_bytes())
   rng=random.Random(42)
   for i in range(128):
    law=['linear','progressive','series','parallel'][i%4];t=rng.uniform(1,100);d={'law':law,'k1_n_m':10**rng.uniform(1,5),'k2_n_m':10**rng.uniform(1,5),'preload_n':rng.uniform(0,1000) if law in ('linear','progressive') else 0,'travel_mm':t,'knee_mm':t*rng.uniform(.01,.99),'points':rng.randint(5,101)}
    r=run(exe,d,300);self.assertEqual(len(r['native']['points']),d['points']);self.assertLess(r['max_force_error_n'],1e-3)
   print('NATIVE SPRING 128 randomized curves plus four analytic examples',flush=True)
 def test_guard_inputs_and_memory(self):
  for d in [{**D,'law':'unknown'},{**D,'k1_n_m':0},{**D,'preload_n':-1},{**D,'travel_mm':101},{**D,'points':True},{**D,'law':'progressive','knee_mm':40},{**D,'law':'series'},{**D,'path':'bad'}]:
   with self.subTest(d=d),self.assertRaises(ValueError):normalize(d)
  with self.assertRaisesRegex(ValueError,'128 MiB'):run(find_solver(),D,127)
