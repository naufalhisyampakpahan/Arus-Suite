import tempfile,time,unittest,csv,math
import numpy as np
from arus.server import Workbench
from arus.core import find_solver
def wait(w):
 for _ in range(900):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-10:]
def sst(w):
 w.edit({'action':'dimensions','lengths':[.2,.04,.04],'cells':[24,8,8]})
 w.edit({'action':'material','mode':'database','material':'air','temperature':300,'pressure':101325})
 w.edit({'action':'boundary_type','boundary':'xmin','type':'velocity-inlet','velocity_mode':'normal','value':5,'intensity':.05,'length_scale':.003})
 w.edit({'action':'numerics','algorithm':'simplec','scheme':'upwind','turbulence':'k-omega-sst','tolerance':.0001,'iterations':1000,'momentum_relaxation':.6,'pressure_relaxation':.3})
 w.start('flow',2);wait(w)
def query(w,c,metric='y_plus',lower=None,upper=None):
 return w.native_wall({'mode':'query','series':'wall_ymin','metric':metric,'source_sha256':c['source_sha256'],'lower':lower,'upper':upper})
class WallAudit(unittest.TestCase):
 def test_real_native_yplus_and_layer_change(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());sst(w);rev=w.revision();c=w.native_wall({'mode':'catalogue'});r=query(w,c,lower=0,upper=1);raw=w.out/'wall_ymin.csv';original=raw.read_bytes()
   values=[float(x['y_plus']) for x in csv.DictReader(line for line in raw.read_text().splitlines() if not line.startswith('#'))]
   self.assertEqual(r['stats']['count'],192);self.assertAlmostEqual(r['stats']['mean'],np.mean(values));self.assertAlmostEqual(r['stats']['p95'],np.percentile(values,95));self.assertEqual(r['stats']['band']['above'],192);self.assertTrue(r['projection']['axis_aligned_planar']);self.assertEqual(r['turbulence_model'],'k-omega-sst')
   shear=query(w,c,'shear_magnitude');self.assertGreater(shear['stats']['max'],.1);self.assertEqual(w.revision(),rev);self.assertEqual(raw.read_bytes(),original)
   raw.write_bytes(original+b'\n')
   with self.assertRaisesRegex(ValueError,'catalogue changed'):query(w,c)
   raw.write_bytes(original)
   for d in ({'mode':'query','series':'../../foreign','metric':'y_plus','source_sha256':c['source_sha256'],'lower':None,'upper':None},{'mode':'query','series':'wall_ymin','metric':'pressure','source_sha256':c['source_sha256'],'lower':0,'upper':1}):
    with self.assertRaises(ValueError):w.native_wall(d)
   segments=[{'to':.008,'cells':4,'ratio':2},{'to':.032,'cells':8,'ratio':1},{'to':.04,'cells':4,'ratio':.5}]
   w.edit({'action':'mesh_segments','axis':'y','segments':segments,'budget':20000})
   with self.assertRaises(ValueError):w.native_wall({'mode':'catalogue'})
   w.start('flow',2);wait(w);new=query(w,w.native_wall({'mode':'catalogue'}));self.assertLess(new['stats']['mean'],r['stats']['mean']);self.assertEqual(new['stats']['count'],192)
   print('NATIVE YPLUS coarse/graded',r['stats'],new['stats'],flush=True)
 def test_laminar_no_inferred_yplus(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
   c=w.native_wall({'mode':'catalogue'});m=next(r['metrics'] for r in c['walls'] if r['series']=='wall_ymin')
   self.assertNotIn('y_plus',m);self.assertIn('shear_magnitude',m);r=query(w,c,'shear_magnitude');self.assertGreater(r['stats']['max'],0)
   with self.assertRaisesRegex(ValueError,'not exported'):query(w,c)
