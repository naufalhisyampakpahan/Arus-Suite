import tempfile,time,unittest,math,hashlib
from arus.server import Workbench
from arus.core import find_solver
def wait(w,expected='done'):
 for _ in range(900):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase==expected,(w.phase,list(w.logs)[-10:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class ShellCavity(unittest.TestCase):
 def test_native_two_openings_partition_and_CFD(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':60});wait(w)
   old=w.cad_ref;hashes={k:sha(old/k) for k in ('fluid.step','wall.step')};c=w.cad_workplanes();ids=[f['id'] for f in c['faces'] if abs(f['center_mm'][0])<1e-6 or abs(f['center_mm'][0]-100)<1e-6]
   d={'operation':'shell_cavity','face_hash':c['face_hash'],'face_ids':ids,'thickness_mm':5}
   for bad in ({**d,'face_hash':'0'*64},{**d,'face_ids':[]},{**d,'face_ids':[1,1]},{**d,'face_ids':list(range(1,7))},{**d,'thickness_mm':0}):
    with self.assertRaises(ValueError):w.cad_start('feature',bad)
   w.cad_start('feature',{**d,'thickness_mm':40});wait(w,'error');self.assertEqual(w.cad_ref,old);self.assertEqual(hashes,{k:sha(old/k) for k in hashes})
   w.cad_start('feature',d);wait(w);m=w.cad_meta();self.assertNotEqual(w.cad_ref,old);self.assertTrue(m['wall_available']);self.assertTrue(m['meshable'])
   self.assertAlmostEqual(m['volume_m3'],.00035,places=12);self.assertAlmostEqual(m['wall_volume_m3'],.00013,places=12)
   sh=m['shell_cavity'];self.assertEqual(sh['overlap_volume_mm3'],0);self.assertLess(sh['relative_partition_error'],1e-9);self.assertEqual([o['area_mm2'] for o in sh['openings']],[3500,3500]);self.assertTrue(all(o['mesh_face_id'] for o in sh['openings']))
   self.assertEqual(hashes,{k:sha(old/k) for k in hashes});self.assertFalse(m['parametric_history']['replayable'])
   with self.assertRaisesRegex(ValueError,'Stale'):w.cad_start('feature',d)
   in_id,out_id=[o['mesh_face_id'] for o in sh['openings']];assign={str(f['id']):'inlet' if f['id']==in_id else 'outlet' if f['id']==out_id else 'wall' for f in m['faces']}
   w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'fluid_confirmed':True,'assignments':assign});wait(w)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   print('SHELL NATIVE CFD',sh,w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],flush=True)
 def test_one_opening_exact_and_curved_selection_guard(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'extrude','points':[[0,0],[100,0],[100,80],[0,80]],'height':60});wait(w)
   c=w.cad_workplanes();i=next(f['id'] for f in c['faces'] if abs(f['center_mm'][2]-60)<1e-6)
   w.cad_start('feature',{'operation':'shell_cavity','face_hash':c['face_hash'],'face_ids':[i],'thickness_mm':5});wait(w)
   m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],.0003465,places=12);self.assertAlmostEqual(m['wall_volume_m3'],.0001335,places=12);self.assertEqual(len(m['shell_cavity']['openings']),1)
   w.cad_start('build',{'shape':'pipe','diameter':40,'length':100});wait(w);c=w.cad_workplanes();curve=next(f['id'] for f in c['faces'] if not f['planar'])
   with self.assertRaises(ValueError):w.cad_start('feature',{'operation':'shell_cavity','face_hash':c['face_hash'],'face_ids':[curve],'thickness_mm':5})
