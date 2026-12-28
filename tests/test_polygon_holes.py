"""Native multi-loop polygon voids, concave containment and actual CFD."""
import tempfile,time,unittest,math
from pathlib import Path
from arus.cad_worker import dimensions,build
from arus.core import find_solver
from arus.server import Workbench
from arus.polygon_holes import normalize_polygon_holes
BASE={'shape':'extrude','points':[[-80,-60],[80,-60],[80,60],[-80,60]],'height':100,'holes':[{'x':-20,'y':30,'radius':8}],'polygon_holes':[[[-60,-40],[-20,-40],[-40,-10]],[[20,-40],[55,-40],[55,-15],[40,-15],[40,5],[20,5]],[[20,30],[40,30],[40,45],[20,45]]]}
def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-15:]
class PolyHoles(unittest.TestCase):
 def test_geometry_guards(self):
  for holes in ([[[0,0],[20,20],[0,20],[20,0]]],[[[70,0],[80,0],[70,10]]],[[[-24,30],[-16,30],[-20,36]]],[[[0,0],[20,0],[20,20],[0,20]],[[5,5],[10,5],[10,10]]],[[[0,0],[20,0],[20,20],[0,20]],[[20,0],[30,0],[30,10]]],[[[0,0],[10,0],[5,0],[10,10],[0,10]]]):
   with self.subTest(holes=holes),self.assertRaises(ValueError):dimensions({**BASE,'polygon_holes':holes})
  outer={'shape':'extrude','points':[[-50,-50],[50,-50],[50,50],[10,50],[10,-10],[-10,-10],[-10,50],[-50,50]]}
  with self.assertRaisesRegex(ValueError,'crosses'):normalize_polygon_holes([[[-30,25],[30,25],[30,35],[-30,35]]],outer)
  circle={'shape':'circle_extrude','cx':0,'cy':0,'radius':20}
  with self.assertRaises(ValueError):normalize_polygon_holes([[[15,15],[18,15],[18,18]]],circle)
 def test_actual_three_planes_and_flow(self):
  # Area: outer 19200, triangle 600, concave loop 1275, rectangle 300 and circle π8².
  expected=(19200-600-1275-300-math.pi*64)*100*1e-9
  import json
  for plane in ('XY','YZ','XZ'):
   with tempfile.TemporaryDirectory() as t:
    build({**BASE,'plane':plane,'offset':15},Path(t));a=json.loads((Path(t)/'cad-meta.json').read_text());self.assertTrue(a['cad_valid']);self.assertAlmostEqual(a['volume_m3'],expected,places=10)
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());draft={'mode':'polygon','points':BASE['points'],'height':100,'snap':5,'closed':True,'holes':BASE['holes'],'polygon_holes':BASE['polygon_holes'][:2],'inner_draft':BASE['polygon_holes'][2][:2]};w.save_sketch(draft)
   self.assertEqual(Workbench(t,find_solver()).sketch_draft()['inner_draft'],draft['inner_draft'])
   w.cad_start('build',BASE);wait(w);m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],expected,places=10);w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w);w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   print('NATIVE POLYGON HOLES FLOW',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
