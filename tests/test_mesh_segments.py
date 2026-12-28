import tempfile,time,unittest
from pathlib import Path
from arus.server import Workbench
from arus.core import Case,find_solver
from arus.mesh_segments import preview
Y=[{'to':.05,'cells':4,'ratio':4},{'to':.45,'cells':8,'ratio':1},{'to':.5,'cells':4,'ratio':.25}]
X=[{'to':.5,'cells':4,'ratio':2},{'to':2.,'cells':8,'ratio':1}]
def wait(w):
 for _ in range(900):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-10:]
class MeshSegments(unittest.TestCase):
 def test_native_multi_axis_and_refinement(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());orig=w.project.case;before=orig.read_bytes();rev=w.revision()
   d={'axis':'y','segments':Y,'budget':20000};r=w.mesh_segments_preview(d)
   self.assertAlmostEqual(r['metrics']['first_m'],.005490135616984009);self.assertEqual(r['total_cells'],3072);self.assertEqual(w.revision(),rev);self.assertEqual(orig.read_bytes(),before)
   w.edit({'action':'mesh_segments',**d});w.edit({'action':'mesh_segments','axis':'x','segments':X,'budget':20000})
   self.assertEqual(Case(w.project.case).value('mesh','generate','cells'),[12,16,8]);self.assertEqual(Case(w.project.case).value('mesh','generate','segments','y'),Y)
   with self.assertRaises(ValueError):w.mesh_segments_inspect({'axis':'y'})
   with self.assertRaisesRegex(ValueError,'segment-aware'):w.edit({'action':'dimensions','lengths':[2,1,.5],'cells':[12,16,8]})
   w.start('mesh',2);wait(w);x=w.mesh_segments_inspect({'axis':'x'});y=w.mesh_segments_inspect({'axis':'y'})
   self.assertEqual(y['native_cells'],1536);self.assertLess(y['max_abs_coordinate_error_m'],1e-12);self.assertLess(x['max_abs_coordinate_error_m'],1e-12)
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);self.assertEqual(w.mesh_segments_inspect({'axis':'y'})['native_cells'],1536)
   w.edit({'action':'mesh_config','refine_only':True,'refine':1,'budget':20000});w.start('mesh',2);wait(w);refined=w.mesh_segments_inspect({'axis':'y'});self.assertEqual(refined['native_cells'],12288);self.assertAlmostEqual(refined['actual_metrics']['first_m'],y['actual_metrics']['first_m']/(1+4**(1/6)))
   w.edit({'action':'mesh_segments','axis':'y','segments':[],'budget':20000});g=Case(w.project.case).value('mesh','generate');self.assertNotIn('y',g['segments']);self.assertIn('x',g['segments']);self.assertEqual(g['grading']['y'],{'ratio':1.0,'symmetric':False})
   w.edit({'action':'mesh_segments','axis':'x','segments':[],'budget':20000});self.assertIsNone(Case(w.project.case).value('mesh','generate','segments'));self.assertEqual(orig.read_bytes(),before)
   print('SEGMENT NATIVE',y['actual_metrics'],y['max_abs_coordinate_error_m'],refined['actual_metrics'],flush=True)
 def test_invalid_budget_and_existing_advanced_scope(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());c=Case(w.project.case);d={'axis':'y','segments':Y,'budget':20000}
   for bad in ({**d,'axis':'a'},{**d,'budget':64},{**d,'segments':[{'to':.4,'cells':2,'ratio':1}]},{**d,'segments':[{'to':.5,'cells':1,'ratio':2}]},{**d,'segments':[{'to':.3,'cells':2,'ratio':1},{'to':.2,'cells':2,'ratio':1},{'to':.5,'cells':2,'ratio':1}]}):
    with self.assertRaises(ValueError):preview(c,bad)
   c.set(('mesh','generate','perturb'),.1)
   with self.assertRaisesRegex(ValueError,'unperturbed'):preview(c,d)
