import hashlib,json,subprocess,tempfile,time,unittest
from pathlib import Path
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
from arus.server import Workbench
from arus.core import find_solver,ROOT
from arus.viewer import load_data
from arus.native_derived import FIELDS

def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class NativeDerived(unittest.TestCase):
 def test_exact_native_parity_and_guards(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as scratch:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('mesh',2);wait(w);w.start('flow',2);wait(w)
   run=w.out;rev=w.revision();hashes={p.name:digest(p) for p in run.iterdir() if p.is_file()};base=w.grid
   for invalid in ({'fields':[]},{'fields':['vorticity','vorticity']},{'fields':['unknown']},{'fields':['vorticity'],'restart':'/tmp/foreign'}):
    with self.assertRaises(ValueError):w.native_derived_compute(invalid)
   d=w.native_derived_compute({'fields':list(FIELDS)});self.assertEqual(d['cells'],192);self.assertEqual(w.revision(),rev);self.assertIs(w.grid,base)
   target=Path(scratch)/'direct.vtkhdf';payload={'case':str(w.project.case),'restart':str(run/'restart.h5'),'fields':list(FIELDS),'file':str(target)}
   r=subprocess.run([str(w.exe),'call','post.derive','--json','--quiet','--input','-','--read-root',str(w.project.folder),'--write-root',scratch],input=json.dumps(payload),text=True,capture_output=True,check=True,cwd=w.project.case.parent,timeout=25)
   direct=load_data(target);native=json.loads(r.stdout)['result'];self.assertEqual(d['iteration'],native['iteration']);self.assertEqual(d['fields'],native['datasets'])
   for field in d['fields']:
    a=vtk_to_numpy(w._derived[1].GetCellData().GetArray(field));b=vtk_to_numpy(direct.GetCellData().GetArray(field));np.testing.assert_array_equal(a,b)
    stat=next(x for x in d['stats'] if x['field']==field);self.assertEqual(stat['min'],float(b.min()));self.assertEqual(stat['max'],float(b.max()))
   view=w.view({'field':'q_criterion','derived_key':d['key'],'mode':'slice'});self.assertEqual(view['derived']['iteration'],d['iteration']);self.assertGreater(len(view['positions']),0)
   sample=w.sample({'field':'q_criterion','derived_key':d['key'],'start':[1,.25,.25]})['samples'][0];self.assertEqual(sample['value'],float(vtk_to_numpy(direct.GetCellData().GetArray('q_criterion'))[sample['cell']]))
   self.assertEqual({p.name:digest(p) for p in run.iterdir() if p.is_file()},hashes)
   new=w.native_derived_compute({'fields':['vorticity']});self.assertNotEqual(new['key'],d['key'])
   with self.assertRaisesRegex(ValueError,'stale'):w.view({'field':'q_criterion','derived_key':d['key']})
   restart=run/'restart.h5';original=restart.read_bytes();restart.write_bytes(original+b'changed')
   with self.assertRaisesRegex(ValueError,'source changed'):w.view({'field':'vorticity_magnitude','derived_key':new['key']})
   restart.write_bytes(original);self.assertIsNone(w.native_derived_status()['current']);self.assertEqual(w.revision(),rev)
   print('NATIVE DERIVED PARITY',d['cells'],d['iteration'],len(d['fields']),d['stats'],flush=True)
 def test_cad_mesh_and_transient_explanation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w);w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w);w.start('flow',2);wait(w)
   a=w.native_derived_compute({'fields':list(FIELDS)});self.assertEqual(a['cells'],w.grid.GetNumberOfCells());self.assertGreater(a['cells'],1000)
   w.change_project({'action':'new','name':'Transient','template':'heated-transient'});w.start('flow',2);wait(w)
   self.assertEqual(w.native_derived_status()['reason'],'transient');self.assertIsNone(w.native_derived_status()['current'])
   with self.assertRaisesRegex(ValueError,'transient'):w.native_derived_compute({'fields':['vorticity']})
