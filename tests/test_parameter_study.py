import tempfile,time,unittest,io,zipfile
from arus.server import Workbench
from arus.core import find_solver
class ParameterTests(unittest.TestCase):
 def test_sweep_source_unchanged(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());original=w.project.case.read_bytes()
   bad=[{'key':'run.restart','values':[1,2]},{'key':'fluid.viscosity','values':[1e-3,1e-3]},{'key':'fluid.density','values':[-1,1]}]
   for v in bad:
    with self.assertRaises(ValueError):w.start_parameter_study(v)
   w.start_parameter_study(dict(key='boundary.xmin.normal_velocity',values=[.05,.1,.15],threads=2))
   for _ in range(600):
    if not w.study_task:break
    time.sleep(.1)
   m=w.study_snapshot();self.assertEqual(m['status'],'done',m);rows=m['result']['rows']
   self.assertEqual(len(rows),3);self.assertTrue(all(r['converged'] for r in rows));self.assertEqual(len(set(r['mesh_hash'] for r in rows)),1)
   self.assertTrue(rows[0]['delta_p']<rows[1]['delta_p']<rows[2]['delta_p'])
   for row,expected in zip(rows,[.015,.03,.045]):self.assertAlmostEqual(row['boundary_mass_flows']['xmax'],expected,places=6)
   self.assertEqual(w.project.case.read_bytes(),original);self.assertEqual(w.phase,'idle')
   z=zipfile.ZipFile(io.BytesIO(w.study_archive()));self.assertIn('source-case.zip',z.namelist());self.assertIn('point-3/result.json',z.namelist())
   print('PARAMETER',[(r['value'],r['delta_p'],r['native_estimate_mb']) for r in rows],flush=True)
 def test_bounded_history(self):
  from pathlib import Path
  from arus.core import residuals
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'history.csv';p.write_text("step,momentum_x,continuity\n"+"".join(f"{i},1e-5,2e-6\n" for i in range(1,20001)))
   r=residuals(t,2500);self.assertEqual(len(r),2500);self.assertEqual(r[0]['iteration'],17501);self.assertEqual(r[-1]['iteration'],20000)
if __name__=='__main__':unittest.main(verbosity=2)
