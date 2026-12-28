"""Exact planar swept circular fluid solid, native cap mapping and CFD."""
import math,tempfile,time,unittest
from arus.cad_worker import dimensions
from arus.sweep_path import make_sweep
from arus.server import Workbench
from arus.core import find_solver
BASE={'shape':'sweep_pipe','points':[[0,0],[140,0],[140,120],[300,120]],'diameter':24,'bend_radius':35}
def wait(w):
 for _ in range(1000):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-14:]
class SweepTests(unittest.TestCase):
 def test_kernel_planes_and_complex_paths(self):
  target=420-140+35*math.pi
  for plane in ('XY','YZ','XZ'):
   with self.subTest(plane=plane):
    f,p,L,vol,caps=make_sweep({**BASE,'plane':plane,'offset':20});self.assertTrue(f.isValid());self.assertEqual(len(f.Solids()),1);self.assertAlmostEqual(L,target,places=8);self.assertAlmostEqual(f.Volume(),math.pi*144*target,places=5)
  for path in ([[0,0],[140,0],[220,80],[220,200]],[[0,0],[120,0],[120,120],[240,120],[240,240],[360,240]]):
   f,p,L,vol,caps=make_sweep({**BASE,'points':path});self.assertTrue(f.isValid());self.assertAlmostEqual(f.Volume(),vol,places=5)
 def test_draft_persistence_and_conflict(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());d={'points':[[0,0]],'diameter':24,'bend_radius':35,'plane':'XY','offset':0,'snap':5};rev=w.revision()
   first=w.save_sweep_draft({'expected_version':None,'draft':d});self.assertEqual(w.revision(),rev)
   with self.assertRaisesRegex(ValueError,'changed in another window'):w.save_sweep_draft({'expected_version':None,'draft':d})
   other=Workbench(t,find_solver());self.assertEqual(other.sweep_draft(),first)
   second=other.save_sweep_draft({'expected_version':first['version'],'draft':{**d,'points':[[0,0],[120,0]]}})
   with self.assertRaisesRegex(ValueError,'changed in another window'):w.save_sweep_draft({'expected_version':first['version'],'draft':d})
   self.assertEqual(w.sweep_draft(),second);self.assertEqual(w.phase,'idle')
 def test_invalid_contract_and_actual_flow(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',BASE);wait(w);m=w.cad_meta();source=w.cad_ref
   self.assertTrue(m['sweep_caps_suggested']);self.assertTrue(m['meshable']);self.assertFalse(m['draft_confirmed']);assign=m['draft_assignments'];self.assertEqual(list(assign.values()).count('inlet'),1);self.assertEqual(list(assign.values()).count('outlet'),1)
   for bad in ({'bend_radius':300},{'bend_radius':10},{'diameter':True},{'points':[[0,0],[0,0],[50,0]]},{'points':[[0,0],[140,0],[140,120],[0,120],[0,-20]]},{'points':[[0,0],[120,0],[240,0]]}):
    with self.subTest(bad=bad),self.assertRaises(ValueError):w.cad_start('build',{**BASE,**bad})
    self.assertEqual(w.cad_ref,source);self.assertEqual(w.phase,'done')
   with self.assertRaises(ValueError):w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'assignments':assign,'fluid_confirmed':False})
   w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'assignments':assign,'fluid_confirmed':True});wait(w)
   self.assertGreater(w.cad_meta()['mesh_cells'],1000);w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w)
   self.assertTrue(w.result['solves'][-1]['converged']);print('SWEEP ACTUAL CAD MESH FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)

 def test_wall_separate_and_fluid_preserved(self):
  from arus.cad_worker import read_solid
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{**BASE,'wall_thickness':3});wait(w);m=w.cad_meta();source=w.cad_ref
   length=420-140+35*math.pi;fvol=math.pi*12**2*length;wallvol=math.pi*(15**2-12**2)*length
   self.assertTrue(m['wall_available']);self.assertAlmostEqual(m['volume_m3'],fvol*1e-9,places=10);self.assertAlmostEqual(m['wall_volume_m3'],wallvol*1e-9,places=10)
   self.assertAlmostEqual(read_solid(source/'wall.step').Volume(),wallvol,places=4);self.assertAlmostEqual(read_solid(source/'fluid.step').Volume(),fvol,places=4)
   before=(source/'wall.step').read_bytes()
   for bad in ({'wall_thickness':-1},{'wall_thickness':21},{'wall_thickness':20,'bend_radius':30}):
    with self.assertRaises(ValueError):w.cad_start('build',{**BASE,**bad})
    self.assertEqual(w.cad_ref,source)
   w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'assignments':m['draft_assignments'],'fluid_confirmed':True});wait(w);self.assertEqual((w.cad_ref/'wall.step').read_bytes(),before);self.assertTrue(w.cad_meta()['wall_available']);self.assertAlmostEqual(w.cad_meta()['volume_m3'],m['volume_m3'],places=12)
   w.cad_start('feature',{'operation':'cut','x':-5,'y':-20,'z':-20,'dx':10,'dy':40,'dz':40});wait(w);self.assertFalse(w.cad_meta()['wall_available']);self.assertFalse((w.cad_ref/'wall.step').exists());self.assertEqual((source/'wall.step').read_bytes(),before)
   print('NATIVE SEPARATE WALL',fvol,wallvol,flush=True)
