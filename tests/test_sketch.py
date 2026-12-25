import math,tempfile,time,unittest
from pathlib import Path
from arus.cad_worker import dimensions,build
from arus.server import Workbench
from arus.core import find_solver
from arus.cad import surface_preview
def wait(w):
 for _ in range(400):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-10:]
class SketchTests(unittest.TestCase):
 def test_invalid_profiles(self):
  with self.assertRaises(ValueError):dimensions({'shape':'extrude','points':[[0,0],[100,100],[0,100],[100,0]],'height':100})
  with self.assertRaises(ValueError):dimensions({'shape':'extrude','points':[[0,0],[0,0],[100,0]],'height':100})
  with self.assertRaises(ValueError):dimensions({'shape':'circle_extrude','cx':999,'radius':30,'height':100})
 def test_exact_solids(self):
  with tempfile.TemporaryDirectory() as t:
   import importlib.util
   if not importlib.util.find_spec('cadquery'):self.skipTest('CAD unavailable')
   import json
   for idx,(params,expected) in enumerate([
    ({'shape':'extrude','points':[[-65,-35],[65,-35],[65,45],[0,20],[-65,45]],'height':180},8775*180*1e-9),
    ({'shape':'extrude','points':[[-50,-30],[50,-30],[50,30],[-50,30]],'height':120},100*60*120*1e-9),
    ({'shape':'circle_extrude','cx':12,'cy':-15,'radius':35,'height':150},math.pi*35**2*150*1e-9)]):
    path=Path(t)/str(idx);path.mkdir();build(params,path)
    m=json.loads((path/'cad-meta.json').read_text());self.assertTrue(m['cad_valid']);self.assertTrue(math.isclose(m['volume_m3'],expected,rel_tol=1e-7))
    self.assertTrue(surface_preview(path)['positions'])
 def test_draft_persist_and_invalidation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest('CAD unavailable')
   w.start('flow',2);wait(w);self.assertEqual(w.pipeline()['post']['state'],'ready')
   rev=w.revision()
   d={'mode':'circle','center':[0,0],'radius':35,'height':150,'snap':5,'closed':True,'points':[]}
   w.save_sketch(d);self.assertEqual(w.revision(),rev);self.assertEqual(w.pipeline()['post']['state'],'ready')
   old=w.project.folder.name
   w.change_project({'action':'new','name':'Other','template':'channel'})
   self.assertIsNone(w.sketch_draft())
   w.change_project({'action':'open','id':old});self.assertEqual(w.sketch_draft(),d)
   w.cad_start('build',{'shape':'circle_extrude','cx':0,'cy':0,'radius':35,'height':150});wait(w)
   self.assertEqual(w.pipeline()['mesh']['state'],'stale');self.assertEqual(w.pipeline()['post']['state'],'stale')
   w.cad_start('mesh',{'mesh_size':12,'max_cells':50000});wait(w);self.assertEqual(w.pipeline()['mesh']['state'],'ready')
   self.assertEqual(w.pipeline()['post']['state'],'stale')
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
if __name__=='__main__':unittest.main(verbosity=2)
