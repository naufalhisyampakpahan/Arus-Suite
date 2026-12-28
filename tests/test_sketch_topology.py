"""Parametric topology preview with driving constraints, protected holes and native OCC."""
import tempfile,unittest,math,copy
from arus.server import Workbench
from arus.core import find_solver
from tests.test_rigid_transform import wait
D={'mode':'polygon','points':[[0,0],[100,0],[100,80],[0,80]],'height':20,'snap':5,'closed':True,'plane':'XY','offset':0,'holes':[],'polygon_holes':[],'inner_draft':[],'corner_features':[],'constraints':[{'kind':'horizontal','edge':0},{'kind':'length','edge':0,'delta':100},{'kind':'fixed','vertex':3,'position':[0,80]}]}
def call(w,d,op,index,f=None):return w.sketch_topology({'draft':d,'operation':op,'index':index,'fraction':f})
class SketchTopology(unittest.TestCase):
 def test_constraint_split_rejoin_native_and_history(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.save_sketch(D);old=w.sketch_draft();rev=w.revision();r=call(w,D,'split',0,.4);d=r['candidate_draft']
   self.assertEqual(d['points'],[[0,0],[40,0],[100,0],[100,80],[0,80]]);self.assertEqual(r['net_area_mm2'],8000);self.assertEqual(r['area_change_mm2'],0);self.assertEqual(r['constraints_after'],5);self.assertEqual([x['delta'] for x in d['constraints'] if x['kind']=='length'],[40,60]);self.assertEqual(next(x['vertex'] for x in d['constraints'] if x['kind']=='fixed'),4);self.assertEqual(w.sketch_draft(),old);self.assertEqual(w.revision(),rev)
   w.save_sketch(d);self.assertEqual(w.sketch_draft()['points'],d['points']);w.cad_start('build',r['candidate_profile']);wait(w);self.assertAlmostEqual(w.cad_meta()['volume_m3'],.00016)
   rejoin=call(w,d,'remove',1);self.assertEqual(rejoin['candidate_draft']['points'],old['points']);self.assertEqual(rejoin['area_change_mm2'],0);self.assertEqual(next(x['delta'] for x in rejoin['candidate_draft']['constraints'] if x['kind']=='length'),100);self.assertEqual(next(x['vertex'] for x in rejoin['candidate_draft']['constraints'] if x['kind']=='fixed'),3)
   # wraparound edge, preserve old fixed index and rejoin vertex 0 correctly
   wrap=call(w,D,'split',3,.5)['candidate_draft'];self.assertEqual(wrap['points'][-1],[0,40]);self.assertEqual(next(x['vertex'] for x in wrap['constraints'] if x['kind']=='fixed'),3);self.assertEqual(call(w,wrap,'remove',4)['candidate_draft']['points'],old['points'])
   free={**D,'constraints':[]};q=call(w,free,'remove',0)['candidate_draft'];self.assertEqual(q['points'],[[100,0],[100,80],[0,80]])
   # After split of unconstrained edge, user can drag inserted point to a notch, validated by OCC.
   notch=call(w,free,'split',0,.5)['candidate_draft'];notch['points'][1]=[50,20];w.save_sketch(notch);w.cad_start('build',{'shape':'extrude','points':notch['points'],'height':20,'plane':'XY','offset':0});wait(w);self.assertAlmostEqual(w.cad_meta()['volume_m3'],.00014)
   print('NATIVE SKETCH topology exact split/rejoin 8000 mm², edited notch 7000 mm²',flush=True)
 def test_fail_closed_and_constraints(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base=copy.deepcopy(D)
   for op,ix,f in [('split',0,0),('split',0,1),('split',4,.5),('remove',3,None),('remove',0,None),('remove',1,None),('remove',2,.5)]:
    with self.subTest(op=op,ix=ix),self.assertRaises(ValueError):call(w,base,op,ix,f)
   fixed={**D,'constraints':[],'holes':[{'x':15,'y':10,'radius':5}]}
   with self.assertRaises(ValueError):call(w,fixed,'remove',0)
   corner={**D,'constraints':[],'corner_features':[{'vertex':0,'kind':'fillet','size_mm':5}]}
   with self.assertRaisesRegex(ValueError,'corner'):call(w,corner,'split',0,.5)
   other=call(w,corner,'split',2,.5);self.assertAlmostEqual(other['source_area_mm2'],other['net_area_mm2'])
   self.assertEqual(D,base)
