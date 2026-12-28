"""Native post.datums direct CLI parity, signed flux and read-only scope."""
import hashlib,json,subprocess,tempfile,time,unittest,math
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver,ROOT

def wait(w,phase='done'):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase==phase,list(w.logs)[-12:]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
PLANES=[{'axis':'x','position':.5,'direction':1,'snap':'cut'},{'axis':'x','position':.5,'direction':-1,'snap':'faces'}]
class NativeDatums(unittest.TestCase):
 def test_actual_direct_parity_and_signed_flow(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as scratch:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('mesh',2);wait(w);w.start('flow',2);wait(w);rev=w.revision();case_hash=digest(w.project.case);run=w.out;hashes={p.name:digest(p) for p in run.iterdir() if p.is_file()}
   for invalid in ({'planes':[]},{'planes':PLANES*3},{'planes':[{**PLANES[0],'position':0}]},{'planes':[{**PLANES[0],'direction':True}]},{'planes':[{**PLANES[0],'snap':'other'}]},{'planes':PLANES,'case':'/tmp/foreign'}):
    with self.assertRaises(ValueError):w.native_datum_measure(invalid)
   report=w.native_datum_measure({'planes':PLANES});self.assertEqual(report['run_status'],'done');self.assertGreater(report['iteration'],0);self.assertEqual(report['revision_token'],rev);self.assertEqual(len(report['planes']),2)
   # Independent original CLI using the same original case and explicit datum tables.
   c=Path(scratch)/'direct.toml';c.write_text(w.project.case.read_text()+'\n[[datum]]\nname="arus_plane_1"\ntype="plane"\npoint=[1.0,0.25,0.25]\nnormal=[1.0,0.0,0.0]\nsnap="cut"\n[[datum]]\nname="arus_plane_2"\ntype="plane"\npoint=[1.0,0.25,0.25]\nnormal=[-1.0,0.0,0.0]\nsnap="faces"\n');p=subprocess.run([str(w.exe),'call','post.datums','--input','-','--json','--quiet','--read-root',str(w.project.folder),'--read-root',scratch,'--write-root',scratch],input=json.dumps({'case':str(c),'restart':str(run/'restart.h5'),'datums':['arus_plane_1','arus_plane_2']}),capture_output=True,text=True,check=True,timeout=25)
   direct=json.loads(p.stdout)['result'];self.assertEqual(report['iteration'],direct['iteration']);expected=direct['datums']
   for a,b in zip(report['planes'],expected):self.assertEqual(a['values'],b['values']);self.assertEqual(a['exact'],b['exact'])
   self.assertFalse(report['planes'][0]['exact']);self.assertTrue(report['planes'][1]['exact']);self.assertAlmostEqual(report['planes'][0]['values']['area'],.25,places=12);self.assertAlmostEqual(report['planes'][1]['values']['mass_flow'],-.03,places=10);self.assertGreater(report['planes'][0]['values']['mass_flow'],0);four=w.native_datum_measure({'planes':PLANES+[{'axis':'x','position':.25,'direction':1,'snap':'cut'},{'axis':'y','position':.5,'direction':1,'snap':'cut'}]});self.assertEqual(len(four['planes']),4);self.assertEqual(four['source_sha256'],report['source_sha256']);self.assertEqual(case_hash,digest(w.project.case));self.assertEqual(hashes,{p.name:digest(p) for p in run.iterdir() if p.is_file()});self.assertEqual(w.revision(),rev)
   print('NATIVE DATUM PARITY',[(p['exact'],p['values']['area'],p['values']['mass_flow']) for p in report['planes']],flush=True)
 def test_imported_mesh_and_diagnostic_transient_guards(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w);w.cad_start('mesh',{'mesh_size':10,'max_cells':100000});wait(w);w.start('flow',2);wait(w);a=w.native_datum_measure({'planes':[{'axis':'x','position':.5,'direction':1,'snap':'cut'}]});self.assertGreater(a['planes'][0]['values']['area'],0)
   w.change_project({'action':'new','name':'Diagnostic','template':'channel'});w.edit({'action':'solve','iterations':1,'tolerance':1e-12});w.start('flow',2);wait(w,'diagnostic')
   if w.native_derived_status()['available']:
    diagnostic=w.native_datum_measure({'planes':PLANES});self.assertEqual(diagnostic['run_status'],'diagnostic')
   else:self.assertIn(w.native_derived_status()['reason'],('no_restart','no_result'))
   w.change_project({'action':'new','name':'Transient','template':'heated-transient'});w.start('flow',2);wait(w)
   with self.assertRaisesRegex(ValueError,'transient'):w.native_datum_measure({'planes':PLANES})
