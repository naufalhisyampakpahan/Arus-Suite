import tempfile,time,unittest,hashlib,math
from arus.core import find_solver
from arus.server import Workbench
from arus.rigid_transform import normalize,transform_point
def wait(w):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-8:]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class RigidTransformTests(unittest.TestCase):
 def test_actual_native_revisions_wall_and_flow(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w)
   base=w.cad_ref;old={k:sha(base/k) for k in ('fluid.step','wall.step')};b=w.cad_meta();from arus.cad_worker import read_solid;wall_volume=read_solid(base/'wall.step').Volume()*1e-9
   p={'operation':'translate','offset_mm':[20,-10,5]};w.cad_start('feature',p);wait(w)
   trans=w.cad_ref;m=w.cad_meta();self.assertEqual(m['operation'],'translate');self.assertTrue(m['wall_available']);self.assertTrue(m['meshable']);self.assertTrue((trans/'wall.step').is_file());self.assertAlmostEqual(m['volume_m3'],.00024)
   for v,target in zip(m['bounds_m'],[.02,.12,-.01,.05,.005,.045]):self.assertAlmostEqual(v,target,places=8)
   self.assertAlmostEqual(m['rigid_transform']['volume_relative_error'],0.,places=9);self.assertLess(math.dist(m['rigid_transform']['after_center_mm'],[70,20,25]),1e-8)
   w.cad_start('feature',{'operation':'rotate','axis_vector':[0,0,2],'pivot_mm':[0,0,0],'angle_deg':90});wait(w)
   rot=w.cad_ref;m=w.cad_meta();self.assertTrue(m['wall_available']);self.assertTrue(m['parametric_history']['replayable']);self.assertAlmostEqual(m['wall_volume_m3'],wall_volume,places=10)
   for v,target in zip(m['bounds_m'],[-.05,.01,.02,.12,.005,.045]):self.assertAlmostEqual(v,target,places=8)
   self.assertLess(math.dist(m['rigid_transform']['after_center_mm'],[-20,70,25]),1e-8)
   self.assertEqual(old,{k:sha(base/k) for k in old})
   for invalid in ({'operation':'translate','offset_mm':[0,0,0]},{'operation':'rotate','axis_vector':[0,0,0],'pivot_mm':[0,0,0],'angle_deg':90},{'operation':'rotate','axis_vector':[1,0,0],'pivot_mm':[0,0,0],'angle_deg':360}):
    with self.assertRaises(ValueError):w.cad_start('feature',invalid)
   self.assertEqual(w.cad_ref,rot)
   history=m['parametric_history'];history['base']['length']=120
   w.cad_start('replay',{'base':history['base'],'steps':history['steps']});wait(w);m=w.cad_meta()
   self.assertEqual(m['operation'],'rebuild');self.assertAlmostEqual(m['volume_m3'],.000288);self.assertTrue(m['wall_available'])
   assign={str(f['id']):'inlet' if abs(f['center_mm'][1]-20)<1e-5 else 'outlet' if abs(f['center_mm'][1]-140)<1e-5 else 'wall' for f in m['faces']};self.assertIn('inlet',assign.values());self.assertIn('outlet',assign.values())
   w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'fluid_confirmed':True,'assignments':assign});wait(w);w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w)
   print('TRANSFORM CFD',w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],m['rigid_transform'],flush=True)
 def test_arbitrary_axis_and_guards(self):
  p=normalize({'operation':'rotate','axis_vector':[1,1,1],'pivot_mm':[0,0,0],'angle_deg':120})
  self.assertLess(math.dist(transform_point([3,0,0],p),[0,3,0]),1e-12)
  p=normalize({'operation':'rotate','axis_vector':[0,1,0],'pivot_mm':[1,2,3],'angle_deg':-90})
  self.assertLess(math.dist(transform_point([2,2,3],p),[1,2,4]),1e-12)
  for invalid in ({'operation':'translate','offset_mm':[1,False,2]},{'operation':'translate','offset_mm':[1,2,2001]},{'operation':'translate','offset_mm':[1,2,float('nan')]},{'operation':'rotate','axis_vector':[1,2,0],'pivot_mm':[0,0,0],'angle_deg':0}, {'operation':'translate','offset_mm':[1,2,3],'foreign':'bad'}):
   with self.assertRaises(ValueError):normalize(invalid)
