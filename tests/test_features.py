from pathlib import Path
import json,math,tempfile,unittest,time,shutil,hashlib
from arus.cad_worker import build,make_feature
from arus.server import Workbench
from arus.core import find_solver
def wait(w,ok=True):
 for _ in range(500):
  if w.phase!='running':break
  time.sleep(.1)
 if ok:assert w.phase=='done',list(w.logs)[-12:]
 else:assert w.phase=='error',list(w.logs)[-12:]
class FeaturesTests(unittest.TestCase):
 def test_kernel_features(self):
  import importlib.util
  if not importlib.util.find_spec('cadquery'):self.skipTest('CAD unavailable')
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);base=root/'base';base.mkdir();build({'shape':'box','length':120,'width':80,'height':150,'wall':4},base)
   initial=(base/'fluid.step').read_bytes()
   cases=[('hole',{'x':60,'y':40,'radius':12},(120*80*150-math.pi*12**2*150)*1e-9),('cut',{'x':50,'y':-5,'z':40,'dx':30,'dy':20,'dz':30},(120*80*150-30*15*30)*1e-9),('union',{'x':100,'y':20,'z':40,'dx':50,'dy':40,'dz':40},(120*80*150+30*40*40)*1e-9),('fillet',{'amount':3,'edges':[1]},None),('chamfer',{'amount':3,'edges':[1]},None),('revolve',{'points':[[20,0],[60,0],[60,100],[20,100]],'angle':180},math.pi*(60**2-20**2)*100*.5e-9)]
   for op,args,expected in cases:
    f=root/op;f.mkdir();shutil.copyfile(base/'fluid.step',f/'source.step');shutil.copyfile(base/'cad-meta.json',f/'source-cad.json');make_feature({'operation':op,**args},f)
    m=json.loads((f/'cad-meta.json').read_text());self.assertTrue(m['cad_valid']);self.assertTrue(m['meshable']);self.assertGreater(len(m['edges']),0)
    if expected is not None:self.assertAlmostEqual(m['volume_m3'],expected,places=10)
    else:self.assertLess(m['volume_m3'],.00144)
   self.assertEqual((base/'fluid.step').read_bytes(),initial)
 def test_disconnected_or_outside_rejected(self):
  import importlib.util
  if not importlib.util.find_spec('cadquery'):self.skipTest('CAD unavailable')
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);base=root/'base';base.mkdir();build({'shape':'box','length':120,'width':80,'height':150,'wall':4},base)
   for op,args in [('union',{'x':300,'y':20,'z':40,'dx':20,'dy':20,'dz':20}),('cut',{'x':300,'y':20,'z':40,'dx':20,'dy':20,'dz':20}),('fillet',{'amount':3,'edges':[999]}),('revolve',{'points':[[-20,0],[30,0],[30,100],[-20,100]],'angle':180})]:
    p=root/op;p.mkdir();shutil.copyfile(base/'fluid.step',p/'source.step');shutil.copyfile(base/'cad-meta.json',p/'source-cad.json')
    with self.assertRaises(Exception):make_feature({'operation':op,**args},p)
    self.assertFalse((p/'cad-meta.json').exists())
 def test_revision_and_solver(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest('CAD unavailable')
   w.cad_start('build',{'shape':'box','length':120,'width':80,'height':150,'wall':4});wait(w)
   source=w.cad_ref;original=(source/'fluid.step').read_bytes()
   before=list(source.parent.iterdir());hash0=w.cad_meta()['edge_hash']
   with self.assertRaisesRegex(ValueError,'Stale edge reference'):
    w.cad_start('feature',{'operation':'fillet','amount':3,'edges':[1],'edge_hash':'0'*64})
   self.assertEqual(w.cad_ref,source);self.assertEqual(list(source.parent.iterdir()),before);self.assertEqual(w.phase,'done')
   w.cad_start('feature',{'operation':'hole','x':60,'y':40,'radius':12});wait(w)
   modified=w.cad_ref;self.assertNotEqual(source,modified)
   with self.assertRaisesRegex(ValueError,'Stale edge reference'):
    w.cad_start('feature',{'operation':'chamfer','amount':3,'edges':[1],'edge_hash':hash0})
   self.assertEqual(w.cad_ref,modified)
   self.assertEqual((source/'fluid.step').read_bytes(),original)
   self.assertFalse(w.cad_meta()['mesh_ready']);self.assertTrue(w.cad_meta()['meshable'])
   # Invalid feature preserves the successful previous revision.
   w.cad_start('feature',{'operation':'cut','x':300,'y':20,'z':40,'dx':20,'dy':20,'dz':20});wait(w,False);self.assertEqual(w.cad_ref,modified)
   rev=next(r['id'] for r in w.cad_history() if r['name']=='box')
   w.select_cad_revision(rev);self.assertEqual(w.cad_ref,source)
   rev=next(r['id'] for r in w.cad_history() if r['name']=='hole')
   w.select_cad_revision(rev);self.assertEqual(w.cad_ref,modified)
   m=w.cad_meta();assign={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-6 else 'outlet' if abs(f['center_mm'][2]-150)<1e-6 else 'wall' for f in m['faces']}
   w.cad_start('mesh',{'mesh_size':15,'max_cells':180000,'fluid_confirmed':True,'assignments':assign});wait(w)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}})
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   print('FEATURE SOLVE',w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'])
if __name__=='__main__':unittest.main(verbosity=2)
