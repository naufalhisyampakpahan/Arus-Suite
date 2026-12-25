import tempfile,time,unittest,json
from pathlib import Path
from arus.server import Workbench
from arus.core import Case,find_solver
def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class MeshToolsTests(unittest.TestCase):
 def test_native_mesh_config_and_study(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());original=Case(w.project.case).doc.unwrap()
   w.edit({'action':'mesh_config','dimension':3,'type':'hex','cells':[12,4,4],'refine':0,'budget':20000,'grading':{'y':{'ratio':2,'symmetric':True}}})
   c=Case(w.project.case).doc.unwrap();self.assertEqual(c['boundary'],original['boundary']);self.assertEqual(c['mesh']['generate']['upper'],original['mesh']['generate']['upper'])
   self.assertEqual(c['mesh']['generate']['grading']['y']['ratio'],2)
   with self.assertRaises(ValueError):w.edit({'action':'mesh_config','dimension':3,'type':'tet','cells':[100,100,100],'refine':1,'budget':20000})
   # Use uniform mesh for a controlled refinement study.
   w.edit({'action':'mesh_config','dimension':3,'type':'hex','cells':[12,4,4],'refine':0,'budget':20000,'grading':{}})
   w.start('mesh',2);wait(w);s=w.snapshot();self.assertEqual(s['inspection']['quality']['cells'],192)
   h=w.mesh_hist({'field':'volume'});self.assertEqual(sum(b['count'] for b in h['bins']),192)
   w.start('flow',2);wait(w)
   originalrun=w.out;digest=w.case_digest();grid=w.grid
   self.assertEqual(w.snapshot()['inspection']['quality']['cells'],192)
   assert w.view({'mesh_inspection':True,'field':'non_orthogonality'})['positions']
   self.assertIs(w.grid,grid)
   with self.assertRaises(ValueError):w.start_study({'levels':[0,1,2],'budget':10000,'threads':2})
   w.start_study({'levels':[0,1,2],'budget':20000,'threads':2})
   with self.assertRaises(ValueError):w.guard_idle()
   for _ in range(700):
    if w.study_task is None:break
    time.sleep(.1)
   m=w.study_snapshot();self.assertEqual(m['status'],'done',m)
   self.assertTrue(m['result']['valid_for_comparison']);self.assertEqual([x['cells'] for x in m['result']['solves']],[192,1536,12288])
   r=next(x for x in m['result']['uncertainty'] if x['quantity']=='boundaries.xmin.mean_pressure')
   self.assertAlmostEqual(r['gci'],.0855313927,places=5);self.assertEqual(w.case_digest(),digest);self.assertEqual(w.out,originalrun);self.assertIs(w.grid,grid)
   print('Native GCI',r,flush=True)
   w2=Workbench(td,find_solver());self.assertEqual(w2.study_snapshot()['result'],m['result'])
   w2.edit({'action':'solve','iterations':2000,'tolerance':1e-5});self.assertIsNone(w2.study_snapshot())
 def test_generated_types(self):
  for typ,count in (("hex",96),("tet",576)):
   with tempfile.TemporaryDirectory() as td:
    w=Workbench(td,find_solver());w.edit(dict(action='mesh_config',type=typ,dimension=3,cells=[6,4,4],refine=0,budget=10000,grading={}))
    w.start('mesh',2);wait(w);self.assertEqual(w.snapshot()['quality_report']['quality']['cells'],count)
    with self.assertRaises(ValueError):w.edit(dict(action='mesh_config',type='mixed',dimension=3,cells=[6,4,4],budget=10000))
 def test_cad_remesh_preserves_physics(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());w.change_project({'action':'new','name':'Elbow','template':'elbow'});w.start('mesh',2)
   wait(w)
   w.edit({'action':'physics','density':1.4,'viscosity':.000018,'boundary':'inlet','values':{'normal_velocity':'.055'}})
   c=Case(w.project.case).doc.unwrap();old=w.project.case
   w.cad_start('mesh',{'mesh_size':18,'max_cells':100000});wait(w)
   new=Case(w.project.case).doc.unwrap();self.assertEqual(new['fluid'],c['fluid']);self.assertEqual(new['boundary'],c['boundary']);self.assertTrue(old.exists());self.assertNotEqual(old,w.project.case)
   base=w.cad_meta()['mesh_cells']
   w.cad_start('mesh',{'mesh_size':18,'max_cells':100000,'algorithm':'hxt','local_group':'inlet','local_ratio':.5,'local_distance_mm':35});wait(w)
   local=w.cad_meta()['mesh_cells'];self.assertGreater(local,base);self.assertEqual(w.cad_meta()['mesh_controls']['local_group'],'inlet')
   self.assertEqual(Case(w.project.case).doc.unwrap()['fluid'],c['fluid'])
   w.cad_start('mesh',{'mesh_size':20,'max_cells':100000,'algorithm':'delaunay'});wait(w);self.assertEqual(w.cad_meta()['mesh_controls']['algorithm'],'delaunay')
   print('CAD remesh retained physics',new['fluid'],new['boundary']['inlet'],'cells baseline/local',base,local,'Delaunay',w.cad_meta()['mesh_cells'],flush=True)
if __name__=='__main__':unittest.main(verbosity=2)
