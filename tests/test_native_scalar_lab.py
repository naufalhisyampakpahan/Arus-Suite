import tempfile,unittest,math
from arus.core import find_solver
from arus.server import Workbench
from arus.native_scalar_lab import study
def opts(**kw):return {'preset':'light','problem':'advection','schemes':['central','upwind'],'backend':'cpu-serial','threads':1,'target':'scheme',**kw}
class ScalarLab(unittest.TestCase):
 def test_native_actual_orders_and_failed_checks(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rev=w.revision();before=w.project.case.read_bytes();r=w.native_scalar(opts())
   self.assertEqual(r['status'],'finished');c,u=r['reports'];self.assertEqual([x['cells'] for x in c['native']['solves']],[64,512,4096]);self.assertAlmostEqual(c['native']['orders'][-1],2.024609839978832);self.assertAlmostEqual(u['native']['orders'][-1],.8054275515949589)
   self.assertEqual(c['expected_order'],[1.5,2.5]);self.assertEqual(u['expected_order'],[.5,1.5])
   for report in r['reports']:
    a,b=report['native']['solves'][-2:]
    self.assertAlmostEqual(math.log(a['mms']['l2']/b['mms']['l2'],2),report['independent_orders'][-1])
   r=w.native_scalar(opts(target='second_order'));self.assertEqual(r['status'],'failed-checks');self.assertEqual(r['reports'][0]['status'],'finished');self.assertEqual(r['reports'][1]['status'],'failed-checks');self.assertEqual(r['reports'][1]['exit_code'],2)
   self.assertEqual(w.project.case.read_bytes(),before);self.assertEqual(rev,w.revision());self.assertEqual(w.phase,'idle')
   print('SCALAR NATIVE ORDERS',c['native']['orders'],u['native']['orders'],r['reports'][1]['native']['failures'],flush=True)
 def test_standard_and_guards(self):
  exe=find_solver();d=study(exe,opts(preset='standard',problem='diffusion',backend='cpu',threads=2),1024);self.assertEqual(d['status'],'finished')
  for r in d['reports']:
   self.assertEqual(r['native']['solves'][-1]['cells'],32768);self.assertGreater(r['native']['orders'][-1],1.9)
  for d in (opts(schemes=[]),opts(target='anything'),opts(backend='gpu'),opts(threads=3),opts(preset='gigantic'),opts(problem=[]),{**opts(),'case':'/tmp'}):
   with self.assertRaises(ValueError):study(exe,d,1024)
  with self.assertRaises(ValueError):study(exe,opts(preset='standard'),511)
