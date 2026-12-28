"""Native arbitrary-axis circular pattern; analytic and independent intersection checks."""
import tempfile,time,math,unittest,hashlib
from arus.server import Workbench
from arus.core import find_solver
from arus.circular_pattern import normalize,centers,native_pattern
from tests.test_rigid_transform import wait
P={'operation':'circular_holes','center_mm':[0,0,10],'axis_vector':[0,0,1],'radial_vector':[1,0,0],'pitch_radius_mm':30,'hole_radius_mm':4,'count':6,'sweep_deg':360}
BASE={'shape':'circle_extrude','plane':'XY','offset':0,'cx':0,'cy':0,'radius':50,'height':20}
class CircularPattern(unittest.TestCase):
 def test_actual_native_pattern_replay_mesh_flow(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',BASE);wait(w);base=w.cad_ref;sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before=sha(base/'fluid.step')
   w.cad_start('feature',P);wait(w);m=w.cad_meta();proof=m['circular_pattern'];self.assertEqual(len(proof['holes']),6);self.assertAlmostEqual(proof['removed_mm3'],6*math.pi*16*20,places=7);self.assertAlmostEqual(m['volume_m3'],(math.pi*2500*20-6*math.pi*16*20)*1e-9,places=12);self.assertAlmostEqual(proof['minimum_center_spacing_mm'],30);self.assertEqual(before,sha(base/'fluid.step'));self.assertTrue(m['parametric_history']['replayable'])
   old=w.cad_ref;w.cad_start('feature',{**P,'center_mm':[200,200,10]})
   for _ in range(800):
    if w.phase!='running':break
    time.sleep(.05)
   self.assertEqual(w.phase,'error');self.assertEqual(w.cad_ref,old);self.assertIn('does not intersect',' '.join(w.logs))
   h=m['parametric_history'];h['base']['height']=25;w.cad_start('replay',{'base':h['base'],'steps':h['steps']});wait(w);m=w.cad_meta();self.assertAlmostEqual(m['circular_pattern']['removed_mm3'],6*math.pi*16*25,places=7)
   assign={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-6 else 'outlet' if abs(f['center_mm'][2]-25)<1e-6 else 'wall' for f in m['faces']};self.assertIn('inlet',assign.values());self.assertIn('outlet',assign.values())
   w.cad_start('mesh',{'mesh_size':5,'max_cells':100000,'fluid_confirmed':True,'assignments':assign});wait(w)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.04},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w)
   print('NATIVE CIRCULAR PATTERN FLOW',proof,w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],flush=True)
 def test_arbitrary_axis_signed_arc_and_guards(self):
  import cadquery as cq
  p={**P,'center_mm':[10,0,0],'axis_vector':[1,0,0],'radial_vector':[0,1,0],'count':4,'sweep_deg':-180}
  a=cq.Solid.makeCylinder(50,20,cq.Vector(0,0,0),cq.Vector(1,0,0));f,_,proof=native_pattern(a,p);self.assertAlmostEqual(proof['removed_mm3'],4*math.pi*16*20,places=7);self.assertLess(math.dist(proof['holes'][-1]['center_mm'],[10,-30,0]),1e-8);self.assertLess(proof['holes'][1]['center_mm'][2],0);self.assertTrue(f.isValid())
  for bad in [{**P,'axis_vector':[0,0,0]},{**P,'radial_vector':[0,0,2]},{**P,'count':25},{**P,'count':True},{**P,'sweep_deg':10},{**P,'hole_radius_mm':20},{**P,'pitch_radius_mm':0},{**P,'foreign':'bad'}]:
   with self.subTest(bad=bad),self.assertRaises(ValueError):normalize(bad)
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w);old=w.cad_ref
   with self.assertRaisesRegex(ValueError,'separate wall'):w.cad_start('feature',P)
   self.assertEqual(w.cad_ref,old);self.assertTrue(w.cad_meta()['wall_available'])
