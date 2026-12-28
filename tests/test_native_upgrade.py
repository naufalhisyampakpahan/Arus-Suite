"""Native legacy migration, independent CLI parity and actual flow equivalence."""
import hashlib,json,subprocess,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
from arus.server import Workbench
from arus.core import find_solver
from arus.native_upgrade import preview

def wait(w):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def apply(w,a):return w.native_case_upgrade({'mode':'apply','case_sha256':a['case_sha256'],'candidate_sha256':a['candidate_sha256']})
class NativeMigration(unittest.TestCase):
 def test_direct_native_and_flow_equivalence(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as s:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('mesh',2);wait(w);w.start('flow',2);wait(w)
   old=w.project.case;original=old.read_bytes();prior=w.out;files={p.name:sha(p) for p in prior.iterdir() if p.is_file()};rev=w.revision()
   fields={w.grid.GetCellData().GetArrayName(i):vtk_to_numpy(w.grid.GetCellData().GetArray(i)).copy() for i in range(w.grid.GetCellData().GetNumberOfArrays())}
   a=w.native_case_upgrade({'mode':'preview'})
   self.assertEqual((a['source_format'],a['target_format']),('0.6','0.7'));self.assertTrue(a['changed']);self.assertTrue(a['format_check_passed']);self.assertIn('pressure_values',a['diff']);self.assertIn('gauge',a['diff'])
   self.assertEqual(w.revision(),rev);self.assertEqual(old.read_bytes(),original)
   p=Path(s)/'direct.toml';p.write_bytes(original)
   direct=subprocess.run([str(w.exe),'case','upgrade','--write','--json',str(p)],capture_output=True,text=True,check=True,timeout=12)
   self.assertEqual(a['notes'],json.loads(direct.stdout)['files'][0]['notes'])
   self.assertEqual(a['candidate_sha256'],sha(p));self.assertEqual(a['case_sha256'],sha(old))
   for bad in ({'mode':'apply','case_sha256':'wrong','candidate_sha256':a['candidate_sha256']},{'mode':'preview','path':str(p)},{'mode':'apply','case_sha256':a['case_sha256']}):
    with self.assertRaises(ValueError):w.native_case_upgrade(bad)
   self.assertEqual(w.project.case,old)
   b=apply(w,a);self.assertTrue(b['original_preserved']);self.assertTrue(b['native_resolve_passed']);self.assertEqual(w.project.case.parent,old.parent);self.assertEqual(w.project.case.read_bytes(),p.read_bytes());self.assertEqual(old.read_bytes(),original);self.assertEqual(w.phase,'idle')
   self.assertEqual({p.name:sha(p) for p in prior.iterdir() if p.is_file()},files);self.assertEqual(Workbench(t,find_solver()).project.case,w.project.case)
   current=w.native_case_upgrade({'mode':'preview'});self.assertFalse(current['changed'])
   with self.assertRaisesRegex(ValueError,'already'):apply(w,current)
   w.start('mesh',2);wait(w);w.start('flow',2);wait(w)
   for name,oldarr in fields.items():
    v=w.grid.GetCellData().GetArray(name);self.assertIsNotNone(v,name)
    np.testing.assert_allclose(vtk_to_numpy(v),oldarr,rtol=1e-11,atol=1e-11,err_msg=name)
   print('NATIVE LEGACY GAUGE MIGRATION PARITY',len(fields),'cell arrays,',w.grid.GetNumberOfCells(),'cells',flush=True)
 def test_failed_persist_future_and_stale(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());old=w.project.case;original=old.read_bytes();a=w.native_case_upgrade({'mode':'preview'})
   with patch.object(w.project,'persist',side_effect=OSError('simulated persist error')):
    with self.assertRaisesRegex(OSError,'persist'):apply(w,a)
   self.assertEqual(w.project.case,old);self.assertEqual(old.read_bytes(),original);self.assertEqual(list(old.parent.glob('case-upgraded-*')),[])
   w.edit({'action':'solve','iterations':50,'tolerance':1e-5})
   with self.assertRaisesRegex(ValueError,'stale'):apply(w,a)
   p=w.project.case;p.write_text(p.read_text().replace('0.6','99.0',1))
   future=p.read_bytes()
   with self.assertRaisesRegex(ValueError,'use a newer Foehncraft'):w.native_case_upgrade({'mode':'preview'})
   self.assertEqual(p.read_bytes(),future)
   outside=Path(t)/'foreign.toml';outside.write_bytes(original)
   with self.assertRaisesRegex(ValueError,'current project'):preview(w.exe,outside,w.project.folder)
   self.assertEqual(list(old.parent.glob('case-upgraded-*')),[])
 def test_mesh_relative_assets_preserved(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w)
   with self.assertRaisesRegex(ValueError,'CAD mesh'):w.native_case_upgrade({'mode':'preview'})
   w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w)
   old=w.project.case;original=old.read_bytes();mesh_hash=w.mesh_digest();a=w.native_case_upgrade({'mode':'preview'})
   if a['changed']:
    apply(w,a);self.assertEqual(old.read_bytes(),original);self.assertEqual(w.mesh_digest(),mesh_hash);self.assertEqual(w.project.case.parent,old.parent)
   w.start('flow',2);wait(w);self.assertGreater(w.grid.GetNumberOfCells(),0)
