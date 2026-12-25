import tempfile,time,unittest
from arus.server import Workbench
from arus.core import find_solver
class AnalyticVerification(unittest.TestCase):
 def test_poiseuille_pressure_and_velocity(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Plane Poiseuille','template':'poiseuille-verification'});w.start('flow',2)
   for _ in range(600):
    if w.phase!='running':break
    time.sleep(.1)
   self.assertEqual(w.phase,'done',list(w.logs)[-20:]);s=w.result['solves'][0];self.assertTrue(s['converged'])
   expected=12*.001*.1*.5/.1**2
   b={x['name']:x for x in s['boundaries']};dp=b['xmin']['mean_pressure']-b['xmax']['mean_pressure'];self.assertLess(abs(dp-expected)/expected,.02)
   self.assertLess(s['errors']['l2'],.005)
   self.assertIn(b'Native analytic verification',w.report())
   print(f'Poiseuille: analytical dP {expected:.6g} Pa, numerical {dp:.8g} Pa; relative L2 {s["errors"]["l2"]:.7g}')
if __name__=='__main__':unittest.main(verbosity=2)
