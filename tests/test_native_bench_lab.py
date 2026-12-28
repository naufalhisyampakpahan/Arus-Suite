import tempfile,unittest,math
from arus.server import Workbench
from arus.core import find_solver
from arus.native_bench_lab import run
def opts(**kw):return {'preset':'light','cases':['channel','cavity'],'threads':2,'iterations':10,'budget_mib':256,**kw}
class NativeBench(unittest.TestCase):
 def test_actual_timing_and_memory_stops(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rev=w.revision();before=w.project.case.read_bytes()
   r=w.native_bench(opts());self.assertEqual(len(r['reports']),4);self.assertEqual(r['unattempted'],[]);self.assertEqual([v['native']['case']['cells'] for v in r['reports']],[1024,8192,1000,8000])
   for row in r['reports']:
    self.assertEqual(row['status'],'no_reference');m=row['native']['metrics'];self.assertGreater(m['mcell_iterations_per_s'],0);self.assertGreater(m['memory_estimate_gib'],0);self.assertAlmostEqual(m['mcell_iterations_per_s'],row['native']['case']['cells']/1e6/m['seconds_per_iteration'])
   stop=w.native_bench(opts(preset='standard',budget_mib=32));self.assertEqual([v['status'] for v in stop['reports']],['out_of_memory','out_of_memory']);self.assertEqual(len(stop['unattempted']),2);self.assertTrue(all('mcell_iterations_per_s' not in row['native']['metrics'] for row in stop['reports']))
   self.assertEqual(w.project.case.read_bytes(),before);self.assertEqual(w.revision(),rev)
   print('NATIVE BENCH',[(v['native']['case']['cells'],v['status'],v['native']['metrics']['mcell_iterations_per_s']) for v in r['reports']],stop['unattempted'],flush=True)
 def test_standard_and_guards(self):
  exe=find_solver();r=run(exe,opts(preset='standard',cases=['cavity'],threads=1),1024)
  self.assertEqual([v['native']['case']['cells'] for v in r['reports']],[8000,27000]);self.assertTrue(all(v['status']=='no_reference' for v in r['reports']))
  for d in (opts(preset=[]),opts(cases=[]),opts(cases=['spray']),opts(threads=8),opts(iterations=100),opts(budget_mib=1024),{**opts(),'record_reference':True}):
   with self.assertRaises(ValueError):run(exe,d,1024)
  with self.assertRaises(ValueError):run(exe,opts(),511)
