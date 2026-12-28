"""Independent mixed ruled loft volume, CAD→mesh→flow, draft schema and real cap mapping."""
import math,tempfile,unittest,time
from arus.loft_stations import make_loft,normalize_loft
from arus.server import Workbench
from arus.core import find_solver
ROWS=[dict(profile_type='circle',z_mm=0,cx_mm=0,cy_mm=0,radius_mm=25),dict(profile_type='rectangle',z_mm=100,cx_mm=10,cy_mm=-7,width_mm=60,depth_mm=40),dict(profile_type='circle',z_mm=160,cx_mm=-15,cy_mm=12,radius_mm=18),dict(profile_type='rectangle',z_mm=260,cx_mm=4,cy_mm=15,width_mm=55,depth_mm=75)]
def wait(w):
 for _ in range(1000):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-15:]
class MixedLoft(unittest.TestCase):
 def test_analytic_kernel_three_planes(self):
  # Independently derived exact volume for these four stations.
  for plane in ('XY','YZ','XZ'):
   f,p,v,caps=make_loft({'profile_type':'mixed','plane':plane,'stations':ROWS});self.assertTrue(f.isValid());self.assertEqual(len(f.Solids()),1);self.assertAlmostEqual(v,562898.9877254879,places=6);self.assertTrue(math.isclose(f.Volume(),v,rel_tol=1e-7));self.assertAlmostEqual(caps[0][1],math.pi*625);self.assertEqual(caps[1][1],4125)
  # Mixed mode also supports adjacent profiles of same shape.
  rows=ROWS[:2]+[dict(ROWS[1],z_mm=150,width_mm=50),dict(ROWS[2],z_mm=200),dict(ROWS[2],z_mm=250,radius_mm=20)]
  f,p,v,caps=make_loft({'profile_type':'mixed','plane':'XY','stations':rows});self.assertTrue(f.isValid());self.assertTrue(math.isclose(f.Volume(),v,rel_tol=1e-6))
 def test_native_mesh_flow_draft_and_validation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base={'shape':'loft_stations','profile_type':'mixed','plane':'XY','stations':ROWS}
   for bad in ({'stations':[ROWS[0],{**ROWS[1],'profile_type':'triangle'}]},{'stations':[ROWS[0],{**ROWS[1],'radius_mm':20}]},{'stations':[ROWS[0],{**ROWS[1],'z_mm':0}]},{'stations':[ROWS[0],{**ROWS[1],'width_mm':0}]}):
    with self.assertRaises(ValueError):normalize_loft({**base,**bad})
   draft=w.save_loft_draft({'expected_version':None,'draft':{**base,'stations':ROWS[:1]}});self.assertEqual(Workbench(t,find_solver()).loft_draft(),draft)
   w.cad_start('build',base);wait(w);m=w.cad_meta();self.assertTrue(m['loft_caps_suggested']);self.assertFalse(m['draft_confirmed']);self.assertTrue(math.isclose(m['volume_m3'],562898.9877254879e-9,rel_tol=1e-6))
   self.assertEqual(sorted(m['draft_assignments'].values()).count('inlet'),1);self.assertEqual(sorted(m['draft_assignments'].values()).count('outlet'),1)
   with self.assertRaises(ValueError):w.cad_start('mesh',{'mesh_size':10,'assignments':m['draft_assignments'],'fluid_confirmed':False})
   w.cad_start('mesh',{'mesh_size':10,'max_cells':100000,'fluid_confirmed':True,'assignments':m['draft_assignments']});wait(w);self.assertGreater(w.cad_meta()['mesh_cells'],500)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);print('MIXED LOFT NATIVE FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
