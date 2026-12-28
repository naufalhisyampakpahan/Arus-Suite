"""Aligned ellipse, circle and rectangle stations, exact integral and real CFD."""
import math,tempfile,unittest,time
from arus.loft_stations import make_loft,normalize_loft
from arus.server import Workbench
from arus.core import find_solver
ROWS=[dict(profile_type="ellipse",z_mm=0,cx_mm=0,cy_mm=0,radius_u_mm=30,radius_v_mm=15),dict(profile_type="ellipse",z_mm=100,cx_mm=10,cy_mm=-5,radius_u_mm=15,radius_v_mm=30),dict(profile_type="rectangle",z_mm=180,cx_mm=5,cy_mm=12,width_mm=50,depth_mm=60),dict(profile_type="circle",z_mm=260,cx_mm=-4,cy_mm=15,radius_mm=25)]
def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-15:]
class EllipticLoft(unittest.TestCase):
 def test_three_plane_aspect_flip_exact(self):
  for plane in ('XY','YZ','XZ'):
   f,p,v,caps=make_loft({'profile_type':'mixed','plane':plane,'stations':ROWS});self.assertTrue(f.isValid());self.assertAlmostEqual(v,526855.0720176524,places=6);self.assertTrue(math.isclose(f.Volume(),v,rel_tol=1e-7));self.assertAlmostEqual(caps[0][1],math.pi*450)
  rows=[{k:v for k,v in r.items() if k!='profile_type'} for r in ROWS[:2]]
  f,p,v,_=make_loft({'profile_type':'ellipse','plane':'XY','stations':rows});self.assertTrue(math.isclose(f.Volume(),153152.6418625024,rel_tol=1e-7))
 def test_mesh_flow_and_draft(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base={'shape':'loft_stations','profile_type':'mixed','plane':'XY','stations':ROWS}
   for bad in ({'stations':[ROWS[0],{**ROWS[1],'radius_v_mm':0}]},{'stations':[ROWS[0],{**ROWS[1],'radius_mm':20}]},{'stations':[ROWS[0],{**ROWS[1],'cx_mm':995}]},{'stations':[ROWS[0],{**ROWS[1],'z_mm':0}]}):
    with self.assertRaises(ValueError):normalize_loft({**base,**bad})
   draft=w.save_loft_draft({'expected_version':None,'draft':{**base,'stations':ROWS[:1]}});self.assertEqual(Workbench(t,find_solver()).loft_draft(),draft)
   w.cad_start('build',base);wait(w);m=w.cad_meta();self.assertTrue(m['loft_caps_suggested']);self.assertFalse(m['draft_confirmed']);self.assertTrue(math.isclose(m['volume_m3'],526855.0720176524e-9,rel_tol=1e-6))
   w.cad_start('mesh',{'mesh_size':10,'max_cells':100000,'fluid_confirmed':True,'assignments':m['draft_assignments']});wait(w);self.assertGreater(w.cad_meta()['mesh_cells'],500)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);print('ELLIPTIC LOFT NATIVE FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
