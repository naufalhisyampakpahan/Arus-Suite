import tempfile,unittest,time,math
from arus.core import Case,find_solver
from arus.server import Workbench
def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class DispersedTests(unittest.TestCase):
 def test_bubble_column_slip(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Bubble column','template':'two-fluid-column'})
   d=dict(action='two_fluid_set',name='air',density=1.2,viscosity=1.8e-5,diameter=.004,surface_tension=.072,initial=0,max_courant=.5,gravity=[0,-9.81,0],inlets={'ymin':{'alpha':.05}},lift='none',wall_lubrication='none',transport='upwind',outer_iterations=10,outer_tolerance=1e-6)
   for bad in [dict(d,density=1200),dict(d,diameter=0),dict(d,inlets={})]:
    with self.assertRaises(ValueError):w.edit(bad)
   w.edit(d);w.start('flow',2);wait(w);s=w.result['solves'][0];m=w.snapshot()
   self.assertTrue(s['converged']);self.assertEqual(len(m['timeline']),5);q=m['two_fluid_summary']['last']
   self.assertTrue(.049<q['alpha_min']<=q['alpha_max']<.052)
   cd=w.grid.GetCellData();ug=cd.GetArray('gas_velocity_y').GetRange();ul=cd.GetArray('velocity_y').GetRange();slip=sum(ug)/2-sum(ul)/2
   alpha=(q['alpha_min']+q['alpha_max'])/2;expected=math.sqrt(2)*(9.81*(998.2-1.2)*.072)**.25/math.sqrt(998.2)*math.sqrt(1-alpha)
   self.assertLess(abs(slip/expected-1),.01);self.assertIn(b'Native dispersed two-fluid diagnostics',w.report())
   self.assertEqual(w.view({'field':'volume_fraction','mode':'slice','frame':0})['range'],[0.,1.])
   print('TWO FLUID',alpha,slip,expected,q['gas_residual'],flush=True)
   w.edit({'action':'two_fluid_remove'});self.assertNotIn('two_fluid',Case(w.project.case).doc.unwrap())
if __name__=='__main__':unittest.main(verbosity=2)
