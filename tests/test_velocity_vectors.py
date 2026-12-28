"""Actual velocity samples from native fields, volume centres, slice and timeline."""
import tempfile,time,unittest,numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from vtkmodules.vtkFiltersCore import vtkCellCenters,vtkCutter
from vtkmodules.vtkCommonDataModel import vtkPlane
from arus.server import Workbench
from arus.core import find_solver
from arus.velocity_vectors import sampled_vectors
def wait(w):
 for _ in range(900):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
OPT={'scope':'volume','limit':64,'scale':1.,'length_mode':'magnitude'}
class VelocityVectors(unittest.TestCase):
 def test_actual_native_values_and_centres(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w);rev=w.revision()
   q={'mode':'slice','axis':'x','position':.475,'frame':None,'vectors':OPT};r=w.velocity_vector_sample(q);self.assertEqual((r['scope'],r['candidate_count'],r['sample_count']),('volume',192,64))
   cc=vtkCellCenters();cc.SetInputData(w.grid);cc.Update();p=vtk_to_numpy(cc.GetOutput().GetPoints().GetData());v=vtk_to_numpy(w.grid.GetCellData().GetArray('velocity'));idx=np.linspace(0,191,64,dtype=int)
   np.testing.assert_array_equal([x['origin_m'] for x in r['rows']],p[idx]);np.testing.assert_array_equal([x['velocity_m_s'] for x in r['rows']],v[idx]);np.testing.assert_allclose([x['speed_m_s'] for x in r['rows']],np.linalg.norm(v[idx],axis=1),rtol=1e-12)
   self.assertEqual(w.revision(),rev);self.assertEqual(r['revision_token'],rev)
   q['vectors']={**OPT,'scope':'display','length_mode':'direction'};s=w.velocity_vector_sample(q);self.assertEqual(s['scope'],'slice');self.assertGreater(s['sample_count'],0);self.assertTrue(all(abs(x['origin_m'][0]-.95)<1e-12 for x in s['rows']));self.assertTrue(all(x['display_length_m']==s['max_display_length_m'] for x in s['rows']))
   plane=vtkPlane();plane.SetOrigin(.95,.25,.25);plane.SetNormal(1,0,0);f=vtkCutter();f.SetCutFunction(plane);f.SetInputData(w.grid);f.Update();actual=vtk_to_numpy(f.GetOutput().GetCellData().GetArray('velocity'));np.testing.assert_array_equal([x['velocity_m_s'] for x in s['rows']],actual)
   rendered=w.view({**q,'field':'speed'});self.assertEqual(rendered['vectors'],{k:v for k,v in s.items() if k not in ('revision_token','project_id','run_id','run_status','frame')})
   print('VELOCITY SAMPLES',r['candidate_count'],r['sample_count'],s['candidate_count'],s['sample_count'],s['rows'][0],flush=True)
 def test_guards_surface_transient_and_lazy_import(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());q={'mode':'surface','axis':'z','position':.5,'frame':None,'vectors':{**OPT,'scope':'display'}}
   with self.assertRaises(ValueError):w.velocity_vector_sample(q)
   w.change_project({'action':'new','name':'Transient','template':'heated-transient'});w.start('flow',2);wait(w)
   a=w.velocity_vector_sample({**q,'frame':0});self.assertEqual(a['scope'],'surface');self.assertIsNotNone(a['frame']);self.assertGreater(a['sample_count'],0)
   for bad in ({'frame':99},{'vectors':{**OPT,'limit':901}},{'vectors':{**OPT,'scale':0}},{'vectors':{**OPT,'scope':'other'}},{'path':'/tmp/foreign'}):
    with self.assertRaises(ValueError):w.velocity_vector_sample({**q,**bad})
  import subprocess,sys,os
  r=subprocess.run([sys.executable,'-c','import sys,arus.server;print("h5py" in sys.modules,"cadquery" in sys.modules)'],capture_output=True,text=True,check=True,timeout=15,env=os.environ)
  self.assertEqual(r.stdout.strip(),'False False')
