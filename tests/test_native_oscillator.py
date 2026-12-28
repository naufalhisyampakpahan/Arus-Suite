"""Original native body.run educational oscillator against closed-form time history."""
import tempfile,unittest,hashlib,math,random
from arus.server import Workbench
from arus.core import find_solver
from arus.native_oscillator_lab import run,normalize
D={'mass_kg':1,'stiffness_n_m':1000,'damping_ratio':.2,'amplitude_mm':5,'cycles':2,'samples_per_cycle':200}
class NativeOscillator(unittest.TestCase):
 def test_native_analytic_energy_and_64_random(self):
  exe=find_solver()
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,exe);old=w.revision();case=w.project.case.read_bytes();r=w.native_oscillator(D);b=r['native']['bodies'][0];self.assertEqual(r['native_tool'],'body.run');self.assertEqual(len(r['rows']),401);self.assertEqual(b['end']['impacts'],0);self.assertLess(r['normalized_lift_error'],1e-6);self.assertLess(r['normalized_velocity_error'],1e-6);self.assertLess(b['ledger_defect_relative'],1e-6);self.assertAlmostEqual(r['initial_relative_energy_j'],.0125);self.assertLess(r['final_relative_energy_j'],.0001);self.assertEqual(hashlib.sha256(r['native_csv'].encode()).hexdigest(),r['native_csv_sha256']);self.assertEqual(w.revision(),old);self.assertEqual(w.project.case.read_bytes(),case)
   undamped=w.native_oscillator({**D,'damping_ratio':0});self.assertAlmostEqual(undamped['final_relative_energy_j'],undamped['initial_relative_energy_j'],places=7)
   rng=random.Random(43);worst=0.
   for i in range(64):
    d={'mass_kg':10**rng.uniform(-1,1),'stiffness_n_m':10**rng.uniform(1,4),'damping_ratio':0 if i%8==0 else rng.uniform(0,.8),'amplitude_mm':rng.uniform(.5,20),'cycles':rng.randint(1,3),'samples_per_cycle':[100,200,400][i%3]}
    q=run(exe,d,300);worst=max(worst,q['normalized_lift_error'],q['normalized_velocity_error']);self.assertEqual(q['native']['bodies'][0]['end']['impacts'],0)
   print('NATIVE OSCILLATOR 64 random exact references, worst normalized error',worst,'default',r['normalized_lift_error'],r['normalized_velocity_error'],b['ledger_defect_relative'],flush=True)
 def test_guards(self):
  for q in [{**D,'mass_kg':0},{**D,'stiffness_n_m':1},{**D,'damping_ratio':1},{**D,'amplitude_mm':21},{**D,'cycles':4},{**D,'samples_per_cycle':150},{**D,'path':'bad'}]:
   with self.subTest(q=q),self.assertRaises(ValueError):normalize(q)
  with self.assertRaisesRegex(ValueError,'128 MiB'):run(find_solver(),D,127)
