"""Bounded pure pattern preview and exact native patterned extrusion."""
import tempfile,time,unittest,math,copy
from arus.server import Workbench
from arus.core import find_solver
from arus.sketch_patterns import preview
DRAFT={'mode':'rectangle','points':[[-100,-100],[100,100]],'closed':True,'height':100,'plane':'XY','offset':0,'holes':[{'x':-55,'y':-55,'radius':6}],'polygon_holes':[[[35,-10],[50,-10],[45,5]]]}
GRID={'kind':'grid','cols':2,'rows':2,'pitch_u_mm':25,'pitch_v_mm':25}
RAD={'kind':'radial','count':3,'center_u_mm':0,'center_v_mm':0,'step_deg':90}
def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
class SketchPattern(unittest.TestCase):
 def test_pure_preview_and_native(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rev=w.revision();raw=w.project.case.read_bytes();original=copy.deepcopy(DRAFT)
   a=w.sketch_pattern({'draft':DRAFT,'selection':{'kind':'circle','index':0},'pattern':GRID});self.assertEqual(a['new_instances'],3);self.assertEqual([(h['x'],h['y']) for h in a['clones']],[(-30,-55),(-55,-30),(-30,-30)])
   self.assertIsNone(w.sketch_draft());self.assertEqual(DRAFT,original);self.assertEqual(w.revision(),rev);self.assertEqual(w.project.case.read_bytes(),raw)
   draft={**DRAFT,'holes':a['candidate_profile']['holes']}
   b=w.sketch_pattern({'draft':draft,'selection':{'kind':'polygon','index':0},'pattern':RAD});self.assertEqual(b['new_instances'],2);self.assertEqual(len(b['candidate_profile']['polygon_holes']),3)
   expected=(40000-4*math.pi*36-3*112.5)*100
   self.assertAlmostEqual(b['analytical_volume_mm3'],expected,places=6);self.assertAlmostEqual(b['clones'][0][0][0],10);self.assertAlmostEqual(b['clones'][0][0][1],35)
   w.cad_start('build',b['candidate_profile']);wait(w);m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],expected*1e-9,places=10);w.cad_start('mesh',{'mesh_size':14,'max_cells':100000});wait(w);w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);print('NATIVE SKETCH PATTERN',m['volume_m3'],w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True)
 def test_invalid_and_no_mutation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());q={'draft':DRAFT,'selection':{'kind':'circle','index':0},'pattern':GRID};rev=w.revision()
   for pat in ({**GRID,'pitch_u_mm':5},{**GRID,'pitch_u_mm':0},{**GRID,'cols':5},{**GRID,'pitch_u_mm':1000},{**RAD,'count':5,'step_deg':90},{**RAD,'center_u_mm':-55,'center_v_mm':-55}):
    with self.subTest(pattern=pat),self.assertRaises(ValueError):w.sketch_pattern({**q,'pattern':pat})
   for bad in ({'selection':{'kind':'polygon','index':99}},{'draft':{**DRAFT,'inner_draft':[[0,0],[2,2]]}},{'path':'/tmp/foreign'}):
    with self.assertRaises(ValueError):w.sketch_pattern({**q,**bad})
   self.assertIsNone(w.sketch_draft());self.assertEqual(w.revision(),rev)
