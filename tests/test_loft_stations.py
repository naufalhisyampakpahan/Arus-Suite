"""Exact actual multi-station loft, native cap mapping and separate draft persistence."""
import math,tempfile,time,unittest
from arus.loft_stations import make_loft,loft_volume,normalize_loft
from arus.server import Workbench
from arus.core import find_solver
RECT=[{'z_mm':z,'cx_mm':x,'cy_mm':y,'width_mm':a,'depth_mm':b} for z,x,y,a,b in [(0,0,0,40,30),(80,12,-6,52,50),(200,-15,15,35,25),(270,10,0,42,35)]]
CIRCLE=[{'z_mm':z,'cx_mm':x,'cy_mm':y,'radius_mm':r} for z,x,y,r in [(0,0,0,20),(80,12,-6,32),(200,-15,15,15),(270,10,0,22)]]
def wait(w):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
class LoftStations(unittest.TestCase):
 def test_actual_kernel_three_planes_and_eight_stations(self):
  for typ,rows in [('rectangle',RECT),('circle',CIRCLE)]:
   for plane in ('XY','YZ','XZ'):
    with self.subTest(typ=typ,plane=plane):
     f,p,exact,caps=make_loft({'profile_type':typ,'plane':plane,'stations':rows});self.assertTrue(f.isValid());self.assertEqual(len(f.Solids()),1);self.assertTrue(math.isclose(f.Volume(),exact,rel_tol=1e-6));self.assertEqual(len(caps),2)
  rows=[{'z_mm':i*50,'cx_mm':i*3,'cy_mm':-i,'radius_mm':20+i%3*5} for i in range(8)];f,p,exact,caps=make_loft({'profile_type':'circle','plane':'XY','stations':rows});self.assertTrue(f.isValid());self.assertTrue(math.isclose(f.Volume(),exact,rel_tol=1e-6))
 def test_draft_version_and_independence(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());draft={'profile_type':'circle','plane':'XY','stations':CIRCLE[:1]};rev=w.revision();a=w.save_loft_draft({'expected_version':None,'draft':draft});self.assertEqual(w.revision(),rev);self.assertIsNone(w.sweep_draft())
   second=Workbench(t,find_solver());self.assertEqual(second.loft_draft(),a);b=second.save_loft_draft({'expected_version':a['version'],'draft':{**draft,'stations':CIRCLE[:2]}})
   with self.assertRaisesRegex(ValueError,'changed in another window'):w.save_loft_draft({'expected_version':a['version'],'draft':draft})
   self.assertEqual(w.loft_draft(),b)
 def test_native_mesh_and_flow(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base={'shape':'loft_stations','profile_type':'rectangle','plane':'XY','stations':RECT};w.cad_start('build',base);wait(w);m=w.cad_meta();source=w.cad_ref;self.assertTrue(m['loft_caps_suggested']);self.assertFalse(m['draft_confirmed']);self.assertAlmostEqual(m['volume_m3'],.00043005833333333336,places=10)
   for bad in ({'stations':RECT[:1]},{'stations':RECT*3},{'stations':[RECT[0],{**RECT[1],'z_mm':0}]},{'stations':[RECT[0],{**RECT[1],'width_mm':0}]},{'profile_type':'mixed'},{'stations':[RECT[0],{**RECT[1],'cx_mm':990}]}):
    with self.subTest(bad=bad),self.assertRaises(ValueError):w.cad_start('build',{**base,**bad})
    self.assertEqual(w.cad_ref,source)
   with self.assertRaises(ValueError):w.cad_start('mesh',{'mesh_size':12,'assignments':m['draft_assignments'],'fluid_confirmed':False})
   w.cad_start('mesh',{'mesh_size':12,'max_cells':100000,'fluid_confirmed':True,'assignments':m['draft_assignments']});wait(w);self.assertGreater(w.cad_meta()['mesh_cells'],500)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);print('LOFT NATIVE FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
