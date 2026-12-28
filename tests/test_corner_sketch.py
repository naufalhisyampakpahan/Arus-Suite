"""Exact tangent fillets/equal setbacks, independent Green area and genuine native CFD."""
import tempfile,time,unittest,math,json
from pathlib import Path
from arus.corner_geometry import corner_profile
from arus.cad_worker import dimensions,build
from arus.server import Workbench
from arus.core import find_solver
PTS=[[-40,-30],[40,-30],[40,30],[-40,30]]
FEAT=[{'vertex':0,'kind':'fillet','size_mm':5},{'vertex':2,'kind':'chamfer','size_mm':8}]
def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
class CornerSketch(unittest.TestCase):
 def test_analytic_and_three_planes(self):
  a=corner_profile(PTS,FEAT);expected=4800-(25-math.pi*25/4)-32
  self.assertAlmostEqual(a['area_mm2'],expected,places=10);self.assertEqual(sum(s['kind']=='arc' for s in a['segments']),1)
  for plane in ('XY','YZ','XZ'):
   with tempfile.TemporaryDirectory() as t:
    build({'shape':'polygon_corner_extrude','points':PTS,'corner_features':FEAT,'height':100,'plane':plane,'offset':15},Path(t));r=json.loads((Path(t)/'cad-meta.json').read_text());self.assertAlmostEqual(r['volume_m3'],expected*100e-9,places=10)
  concave=[[-40,-30],[40,-30],[40,30],[0,0],[-40,30]];c=corner_profile(concave,[{'vertex':3,'kind':'fillet','size_mm':5}]);self.assertAlmostEqual(c['area_mm2'],3602.662472280168,places=6);self.assertLess(next(s['sweep'] for s in c['segments'] if s['kind']=='arc'),0)
  reverse=corner_profile(list(reversed(PTS)),[{'vertex':3,'kind':'fillet','size_mm':5},{'vertex':1,'kind':'chamfer','size_mm':8}]);self.assertAlmostEqual(reverse['area_mm2'],expected,places=9)
 def test_guards_and_actual_flow(self):
  for bad in ([{'vertex':0,'kind':'fillet','size_mm':40},{'vertex':1,'kind':'fillet','size_mm':40}], [{'vertex':0,'kind':'fillet','size_mm':0}],FEAT+[FEAT[0]],[{'vertex':9,'kind':'chamfer','size_mm':5}]):
   with self.assertRaises(ValueError):corner_profile(PTS,bad)
  with self.assertRaises(ValueError):corner_profile([[0,0],[20,0],[40,0],[40,30],[0,30]],[{'vertex':1,'kind':'fillet','size_mm':5}])
  with self.assertRaisesRegex(ValueError,'excludes'):dimensions({'shape':'polygon_corner_extrude','points':PTS,'corner_features':FEAT,'height':100,'holes':[{'x':0,'y':0,'radius':5}]})
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rev=w.revision();raw=w.project.case.read_bytes();a=w.sketch_corners({'points':PTS,'corner_features':FEAT});self.assertEqual(w.revision(),rev);self.assertEqual(w.project.case.read_bytes(),raw)
   draft={'mode':'rectangle','points':[PTS[0],PTS[2]],'closed':True,'height':100,'corner_features':FEAT};w.save_sketch(draft);self.assertEqual(Workbench(t,find_solver()).sketch_draft()['corner_features'],FEAT)
   w.cad_start('build',{'shape':'polygon_corner_extrude','points':PTS,'corner_features':FEAT,'height':100});wait(w);m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],a['area_mm2']*100e-9,places=10);w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w);w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);print('NATIVE 2D CORNER FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
