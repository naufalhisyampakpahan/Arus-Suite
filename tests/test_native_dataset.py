"""Original native HDF5 graph/data parity, source scope, actual export."""
import hashlib,json,subprocess,tempfile,time,unittest
from pathlib import Path
import h5py,numpy as np
from arus.core import find_solver
from arus.server import Workbench
def wait(w,phase='done'):
 for _ in range(1000):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase==phase,list(w.logs)[-12:]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class NativeDataset(unittest.TestCase):
 def test_actual_native_hdf5_and_scope(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as td:
   w=Workbench(t,find_solver());self.assertFalse(w.native_dataset_status()['available']);w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
   old=w.project.case;run=w.out;hashes={p.name:sha(p) for p in run.iterdir() if p.is_file()};raw=old.read_bytes();rev=w.revision()
   self.assertTrue(w.native_dataset_status()['available'])
   for bad in ({'fields':[],'fidelity':None},{'fields':['pressure','pressure'],'fidelity':None},{'fields':['foreign'],'fidelity':None},{'fields':['pressure'],'fidelity':True},{'fields':['pressure'],'fidelity':101},{'fields':['pressure'],'fidelity':None,'file':'/tmp/foreign'}):
    with self.assertRaises(ValueError):w.native_dataset_export(bad)
   a=w.native_dataset_export({'fields':['velocity','pressure'],'fidelity':0});p=w.native_dataset_download(a['ticket']);self.assertEqual(p.parent,w.project.folder/'exports');self.assertEqual(sha(p),a['dataset_sha256'])
   self.assertEqual((a['cells'],a['interior_faces'],a['boundary_faces']),(192,464,224));self.assertAlmostEqual(a['total_cell_volume_m3'],.5,places=10)
   direct=Path(td)/'direct.h5';payload={'source':str(w.grid_path),'file':str(direct),'fields':['velocity','pressure'],'fidelity':0}
   r=subprocess.run([str(w.exe),'call','post.dataset','--json','--quiet','--read-root',str(w.project.folder),'--write-root',td,'--input','-'],input=json.dumps(payload),capture_output=True,text=True,check=True,timeout=25)
   n=json.loads(r.stdout)['result'];self.assertEqual(a['fields'],n['fields']);self.assertEqual(a['patches'],n['patches'])
   with h5py.File(p) as x,h5py.File(direct) as y:
    self.assertEqual(dict(x.attrs),dict(y.attrs));keys=[];x.visititems(lambda k,v:keys.append(k) if isinstance(v,h5py.Dataset) else None)
    for k in keys:np.testing.assert_array_equal(x[k][...],y[k][...])
   self.assertEqual(w.revision(),rev);self.assertEqual(old.read_bytes(),raw);self.assertEqual({p.name:sha(p) for p in run.iterdir() if p.is_file()},hashes)
   # An old ticket cannot serve a changed artifact or case.
   p.write_bytes(p.read_bytes()+b'changed')
   with self.assertRaisesRegex(ValueError,'changed'):w.native_dataset_download(a['ticket'])
   b=w.native_dataset_export({'fields':['speed','zone'],'fidelity':None});self.assertEqual(b['fields'],[['speed',1],['zone',1]])
   w.edit({'action':'solve','iterations':100,'tolerance':1e-5})
   with self.assertRaisesRegex(ValueError,'stale'):w.native_dataset_download(b['ticket'])
   self.assertTrue((w.project.folder/b['relative_file']).is_file())
   print('NATIVE DATASET PARITY',a['cells'],a['interior_faces'],a['boundary_faces'],a['total_cell_volume_m3'],a['size_bytes'],flush=True)
 def test_diagnostic_transient_and_cad(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w)
   w.cad_start('mesh',{'mesh_size':12,'max_cells':100000});wait(w);w.start('flow',2);wait(w)
   a=w.native_dataset_export({'fields':['velocity','pressure'],'fidelity':None});self.assertGreater(a['cells'],500);self.assertGreater(a['boundary_faces'],0)
   w.change_project({'action':'new','name':'diagnostic','template':'channel'});w.edit({'action':'solve','iterations':1,'tolerance':1e-12});w.start('flow',2);wait(w,'diagnostic')
   self.assertEqual(w.native_dataset_status()['reason'],'diagnostic')
   with self.assertRaisesRegex(ValueError,'diagnostic'):w.native_dataset_export({'fields':['pressure'],'fidelity':None})
   w.change_project({'action':'new','name':'transient','template':'heated-transient'});w.start('flow',2);wait(w)
   self.assertEqual(w.native_dataset_status()['reason'],'transient')
   with self.assertRaisesRegex(ValueError,'transient'):w.native_dataset_export({'fields':['pressure'],'fidelity':None})
