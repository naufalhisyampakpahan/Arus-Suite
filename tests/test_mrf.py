import tempfile,time,unittest
from arus.core import Case,find_solver
from arus.server import Workbench
from arus.rotation import wall_velocity
def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class MRFTests(unittest.TestCase):
 def test_couette_frame_reversal_and_guard(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Couette','template':'mrf-couette'})
   d=dict(action='mrf_set',zone='rotor',axis=[0,0,1],origin=[0,0,0],unit='rad/s',speed=8,walls=['inner'],set_wall_motion=False)
   with self.assertRaises(ValueError):w.edit(d)
   w.start('mesh',2);wait(w);self.assertEqual({z['name']:z['cells'] for z in w.zone_catalog()},{'rotor':288,'stator':288})
   for bad in [dict(d,axis=[0,0,0]),dict(d,zone='fake'),dict(d,set_wall_motion=True)]:
    with self.assertRaises(ValueError):w.edit(bad)
   errors=[]
   for omega in (8,-8):
    w.edit(dict(d,speed=omega))
    w.start('flow',2);wait(w);s=w.result['solves'][0];self.assertTrue(s['converged']);errors.append(s['errors']['l2'])
    self.assertLess(s['errors']['l2'],.02);r=s['rotors']['rotors'][0]
    self.assertLess(abs(r['angular_momentum']['relative']),.05);self.assertIn(b'Native rotating-frame results',w.report())
    self.assertTrue(any(x['code']=='LIM001' for x in w.result['limitations']))
    print('MRF',omega,s['errors']['l2'],r['torque'],r['power'],r['angular_momentum']['relative'],flush=True)
   self.assertLess(abs(errors[0]-errors[1]),.005)
   c=Case(w.project.case);c.doc.pop('analytic');w.edit({'action':'toml','text':__import__('tomlkit').dumps(c.doc)})
   w.edit(dict(d,set_wall_motion=True));w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][0]['converged'])
   self.assertLess(abs(w.result['solves'][0]['rotors']['rotors'][0]['torque']+1.04136015e-6),1e-8)
   w.edit({'action':'mrf_remove'});self.assertNotIn('mrf',Case(w.project.case).doc.unwrap())
 def test_wall_velocity(self):
  a=wall_velocity([0,0,1],[.01,.02,0],8)
  v=[eval(x,{"__builtins__":{}},{"x":.04,"y":.01,"z":0}) for x in a]
  self.assertAlmostEqual(v[0],.08);self.assertAlmostEqual(v[1],.24);self.assertAlmostEqual(v[2],0)
if __name__=='__main__':unittest.main(verbosity=2)
