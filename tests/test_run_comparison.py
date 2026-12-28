import tempfile,unittest,time,json,hashlib,shutil
from pathlib import Path
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
from arus.core import find_solver
from arus.server import Workbench
from arus.viewer import load_data
from arus.run_comparison import pressure_signature,same_topology

def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-10:]
def runs(w):
 w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
 old=w.out
 w.edit({'action':'physics','boundary':'xmin','values':{'normal_velocity':.15}});w.start('flow',2);wait(w)
 return old
def contents(run):
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in run.iterdir() if p.is_file()}
class RunComparison(unittest.TestCase):
 def test_actual_native_and_guards(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());old=runs(w);cur=w.out;rev=w.revision();before=[contents(old),contents(cur)]
   self.assertTrue(w.comparison_status()['available']);self.assertEqual(w.comparison_status()['candidates'][0]['id'],old.name)
   args={'baseline_run_id':old.name,'field':'speed'}
   r=w.compare_flow_runs(args);g=w._comparison[1];d=vtk_to_numpy(g.GetCellData().GetArray(r['delta_field']))
   a,b=[vtk_to_numpy(load_data(p/'fields.vtkhdf').GetCellData().GetArray('speed')) for p in (cur,old)]
   np.testing.assert_array_equal(d,a-b);self.assertEqual(r['cells'],192);self.assertAlmostEqual(r['mean'],np.mean(a-b));self.assertAlmostEqual(r['rms'],np.sqrt(np.mean((a-b)**2)))
   self.assertIsNone(w.grid.GetCellData().GetArray(r['delta_field']));self.assertEqual(w.revision(),rev)
   view=w.view({'field':r['delta_field'],'comparison_key':r['key'],'mode':'slice'});self.assertGreater(len(view['positions']),0);self.assertEqual(view['range'],[-r['max_abs'],r['max_abs']]);self.assertEqual(view['comparison']['baseline_run'],old.name)
   for extra in ({'streams':True},{'frame':0},{'vectors':{}},{'comparison_key':'invalid'}):
    with self.assertRaises(ValueError):w.view({'field':r['delta_field'],'comparison_key':r['key'],**extra})
   p=w.compare_flow_runs({**args,'field':'pressure'});self.assertEqual(p['units'],'Pa')
   self.assertEqual([contents(old),contents(cur)],before)
   source=old/'case.resolved.toml';data=source.read_bytes();source.write_bytes(data.replace(b'pressure_values = "gauge"',b'pressure_values = "absolute"'))
   with self.assertRaisesRegex(ValueError,'source changed'):w.view({'field':p['delta_field'],'comparison_key':p['key']})
   with self.assertRaisesRegex(ValueError,'pressure convention'):w.compare_flow_runs({**args,'field':'pressure'})
   source.write_bytes(data)
   for bad in ({**args,'baseline_run_id':'../outside'},{**args,'baseline_run_id':cur.name},{**args,'field':'invalid'},{**args,'path':'/tmp'}):
    with self.assertRaises(ValueError):w.compare_flow_runs(bad)
   # Identical run fields with no delta are neutral, using a genuine repeated solver run.
   w.start('flow',2);wait(w);z=w.compare_flow_runs({'baseline_run_id':cur.name,'field':'speed'})
   self.assertEqual(z['max_abs'],0.);v=w.view({'field':z['delta_field'],'comparison_key':z['key']});self.assertTrue(v['values']);self.assertEqual(set(v['values']),{.5})
   w.edit({'action':'mesh_config','dimension':3,'cells':[10,4,4],'type':'hex','refine':0,'budget':20000})
   self.assertIsNone(w.comparison_status()['current'])
   print('NATIVE COMPARE',r,flush=True)
 def test_topology_pressure_guards(self):
  self.assertEqual(pressure_signature({'fluid':{'pressure_values':'gauge'}}),('gauge',101325.))
  self.assertNotEqual(pressure_signature({'fluid':{'pressure_values':'gauge','operating_pressure':200000}}),('gauge',101325.))
  with self.assertRaises(ValueError):pressure_signature({'fluid':{}})
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());old=runs(w)
   a=load_data(old/'fields.vtkhdf');b=load_data(old/'fields.vtkhdf')
   self.assertTrue(same_topology(a,b));x,y,z=b.GetPoint(0);b.GetPoints().SetPoint(0,x+.001,y,z);self.assertFalse(same_topology(a,b))
