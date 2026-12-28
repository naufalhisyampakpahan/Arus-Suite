"""Native OCC mirror and compatible union, preservation, parametric replay and CFD."""
import tempfile,unittest,math,time,hashlib
from arus.core import find_solver
from arus.server import Workbench
from arus.cad_mirror import normalize,reflect
from tests.test_rigid_transform import wait
M={'operation':'mirror','normal':[1,0,0],'point_mm':[0,0,0],'mode':'join'}
BASE={'shape':'extrude','plane':'XY','offset':0,'height':50,'points':[[0,0],[100,0],[100,60],[70,60],[70,80],[0,80]]}
class MirrorCAD(unittest.TestCase):
 def test_native_join_replay_mesh_and_rejected_disjoint(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',BASE);wait(w)
   base=w.cad_ref;digest=hashlib.sha256((base/'fluid.step').read_bytes()).hexdigest();m=w.cad_meta();self.assertFalse(m['wall_available']);self.assertAlmostEqual(m['volume_m3'],.00037)
   w.cad_start('feature',M);wait(w);m=w.cad_meta();proof=m['mirror_proof'];self.assertAlmostEqual(m['volume_m3'],.00074);self.assertAlmostEqual(proof['overlap_mm3'],0);self.assertAlmostEqual(proof['actual_union_mm3'],740000);self.assertLess(math.dist(proof['actual_mirror_center_mm'],proof['expected_mirror_center_mm']),1e-8);self.assertEqual(digest,hashlib.sha256((base/'fluid.step').read_bytes()).hexdigest());self.assertTrue(m['parametric_history']['replayable'])
   joined=w.cad_ref;w.cad_start('feature',{**M,'point_mm':[250,0,0]})
   for _ in range(800):
    if w.phase!='running':break
    time.sleep(.05)
   self.assertIn(w.phase,('error','failed'));self.assertEqual(w.cad_ref,joined);self.assertIn('connected',' '.join(w.logs))
   h=w.cad_meta()['parametric_history'];h['base']['height']=60
   w.cad_start('replay',{'base':h['base'],'steps':h['steps']});wait(w);m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],.000888)
   assign={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-5 else 'outlet' if abs(f['center_mm'][2]-60)<1e-5 else 'wall' for f in m['faces']}
   self.assertIn('inlet',assign.values());self.assertIn('outlet',assign.values());w.cad_start('mesh',{'mesh_size':10,'max_cells':100000,'fluid_confirmed':True,'assignments':assign});wait(w)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.05},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w)
   print('NATIVE MIRROR JOIN FLOW',proof,w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],flush=True)
 def test_native_overlap_and_noop(self):
  import cadquery as cq
  from arus.cad_mirror import native_mirror
  solid=cq.Solid.makeBox(100,80,50,cq.Vector(0,0,0)).cut(cq.Solid.makeBox(30,20,50,cq.Vector(70,60,0))).clean()
  result,_,proof=native_mirror(solid,{**M,"point_mm":[20,0,0]})
  self.assertAlmostEqual(proof["overlap_mm3"],160000,places=6);self.assertAlmostEqual(result.Volume(),580000,places=6)
  sym=cq.Solid.makeBox(100,80,50)
  with self.assertRaisesRegex(ValueError,"adds no volume"):native_mirror(sym,{**M,"point_mm":[50,0,0]})
 def test_replace_wall_and_strict_plane(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w);base=w.cad_ref
   with self.assertRaisesRegex(ValueError,'separate wall'):w.cad_start('feature',M)
   w.cad_start('feature',{**M,'normal':[1,1,0],'mode':'replace'});wait(w);m=w.cad_meta();self.assertTrue(m['wall_available']);self.assertTrue((w.cad_ref/'wall.step').exists());self.assertAlmostEqual(m['volume_m3'],.00024);self.assertLess(math.dist(m['mirror_proof']['actual_mirror_center_mm'],[-30,-50,20]),1e-7);self.assertLess(math.dist(m['wall_mirror_proof']['actual_mirror_center_mm'],m['wall_mirror_proof']['expected_mirror_center_mm']),1e-7)
   self.assertTrue((base/'wall.step').exists())
  for bad in [{**M,'normal':[0,0,0]},{**M,'normal':[True,0,0]},{**M,'point_mm':[0,0,9000]},{**M,'mode':'both'},{**M,'path':'bad'}]:
   with self.assertRaises(ValueError):normalize(bad)
  self.assertEqual(reflect([3,2,1],normalize({**M,'point_mm':[1,0,0]})),[-1,2,1])
