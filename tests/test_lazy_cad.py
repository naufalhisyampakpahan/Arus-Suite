"""Startup discovery does not import heavy native CAD libraries; first work validates them."""
import os,stat,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from arus.server import Workbench
from arus.core import find_solver
from arus.cad import cad_detected,cad_available

def wait(w,phase='done'):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase==phase,list(w.logs)[-14:]
class LazyCad(unittest.TestCase):
 def test_discovery_is_not_import_probe(self):
  from types import SimpleNamespace
  with patch.dict(os.environ,{},clear=True),patch('arus.cad.importlib.util.find_spec',return_value=object()) as lookup,patch('arus.cad.subprocess.run') as call:
   self.assertTrue(cad_detected());self.assertEqual(lookup.call_count,2);call.assert_not_called()
  with patch.dict(os.environ,{'ARUS_CAD_PYTHON':os.sys.executable}),patch('arus.cad.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='1\n')) as call:
   self.assertTrue(cad_detected());cmd=call.call_args[0][0];self.assertIn('find_spec',cmd[-1]);self.assertNotIn('import cadquery',cmd[-1])
   self.assertTrue(cad_available());cmd=call.call_args[0][0];self.assertIn('import cadquery,gmsh',cmd[-1]);self.assertIn('gmsh.initialize()',cmd[-1])
 def test_actual_first_native_work_is_verified(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());self.assertTrue(w.cad_status);self.assertEqual(w.cad_readiness()['status'],'detected')
   with patch('arus.server.available_mb',return_value=100):
    with self.assertRaisesRegex(ValueError,'256 MiB'):w.cad_start('build',{'shape':'box'})
   self.assertIsNone(w.cad_ref);self.assertEqual(w.phase,'idle')
   w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w);self.assertEqual(w.cad_readiness()['status'],'partial');self.assertTrue(w.cad_readiness()['kernel_verified']);self.assertFalse(w.cad_readiness()['mesh_verified'])
   # Geometric native rejection must not be confused with a missing dependency.
   edge=w.cad_meta()['edges'][0]['id'];w.cad_start('feature',{'operation':'fillet','edges':[edge],'amount':100});wait(w,'error');self.assertTrue(w.cad_status);self.assertEqual(w.cad_readiness()['status'],'partial')
   w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w);self.assertEqual(w.cad_readiness()['status'],'verified')
 @unittest.skipUnless(os.name=='posix','POSIX executable wrapper simulates a broken native loader')
 def test_report_actual_loader_error_without_fake_ready(self):
  with tempfile.TemporaryDirectory() as t:
   wrapper=Path(t)/'broken-cad-python';wrapper.write_text('#!/usr/bin/env python3\nimport sys\nif len(sys.argv)>1 and sys.argv[1]=="-c": print(1)\nelse:\n print("ImportError: simulated DLL load failed",file=sys.stderr);sys.exit(1)\n');wrapper.chmod(wrapper.stat().st_mode|stat.S_IXUSR)
   with patch.dict(os.environ,{'ARUS_CAD_PYTHON':str(wrapper)}):
    w=Workbench(Path(t)/'workspace',find_solver());self.assertEqual(w.cad_readiness()['status'],'detected')
    w.cad_start('build',{'shape':'box'});wait(w,'error');self.assertFalse(w.cad_status);self.assertEqual(w.cad_readiness()['status'],'failed');self.assertIn('DLL load failed',w.cad_readiness()['problem']);self.assertIsNone(w.cad_ref)
    with self.assertRaisesRegex(ValueError,'unavailable'):w.cad_start('build',{'shape':'box'})
if __name__=='__main__':unittest.main(verbosity=2)
