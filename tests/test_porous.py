import tempfile,time,unittest
from arus.core import Case,find_solver
from arus.server import Workbench
from arus.porous import ergun
def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class PorousTests(unittest.TestCase):
 def test_darcy_forchheimer_and_ergun(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Porous channel','template':'porous-channel'})
   data=dict(action='porous_set',zones=['fluid'],porosity=.4,mode='manual',viscous=1e7,inertial=1000)
   with self.assertRaises(ValueError):w.edit(data)
   w.start('mesh',2);wait(w)
   for bad in [dict(data,porosity=0),dict(data,viscous=-1),dict(data,zones=['fake'])]:
    with self.assertRaises(ValueError):w.edit(bad)
   for d,expected in [(data,24),(dict(data,mode='ergun',diameter=.003),234.375)]:
    w.edit(d)
    w.start('flow',2);wait(w);s=w.result['solves'][0]
    self.assertTrue(s['converged']);p={b['name']:b['mean_pressure'] for b in s['boundaries']}
    self.assertLess(abs((p['xmin']-p['xmax'])/expected-1),1e-5)
    self.assertLess(abs(s['mass_imbalance']),1e-8)
    self.assertIn(b'Native porous regions and boundary pressures',w.report())
    print('POROUS',d['mode'],expected,p['xmin']-p['xmax'],flush=True)
   w.edit({'action':'porous_remove'});self.assertNotIn('regions',Case(w.project.case).doc.unwrap())
 def test_ergun_coefficients(self):
  k,f=ergun(.4,.003);self.assertAlmostEqual(k,93750000,places=4);self.assertAlmostEqual(f,10937.5)
if __name__=='__main__':unittest.main(verbosity=2)
