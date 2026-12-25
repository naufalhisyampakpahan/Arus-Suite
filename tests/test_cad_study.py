import tempfile,time,unittest,json,base64,io,zipfile
from pathlib import Path
from arus.server import Workbench
from arus.core import Case,find_solver
from arus.cad_study import compare as cad_compare,sha_file
def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
def study_wait(w):
 for _ in range(1800):
  if w.study_task is None:break
  time.sleep(.1)
 assert w.study_task is None
 m=w.study_snapshot();assert m['status']=='done',m
 return m
class CADStudyTests(unittest.TestCase):
 def test_native_elbow_and_reopen(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Elbow study','template':'elbow'})
   w.edit({'action':'physics','density':1.4,'viscosity':.000018,'boundary':'inlet','values':{'normal_velocity':'.055'}})
   w.start('flow',2);wait(w)
   source=w.project.case;cad=w.cad_ref;source_hash=w.case_digest();mesh_hash=w.mesh_digest();run=w.out;grid=w.grid
   with self.assertRaises(ValueError):w.start_cad_study({'sizes_mm':[26,18,12],'budget':1000,'threads':2})
   with self.assertRaises(ValueError):w.start_cad_study({'sizes_mm':[12,18,26],'budget':100000,'threads':2})
   w.start_cad_study({'sizes_mm':[26,18,12],'budget':100000,'algorithm':'hxt','threads':2})
   with self.assertRaises(ValueError):w.guard_idle()
   m=study_wait(w);r=m['result'];rows=r['solves'];self.assertEqual(len(rows),3)
   self.assertTrue(r['valid_for_comparison'],r);self.assertEqual(w.project.case,source);self.assertEqual(w.case_digest(),source_hash);self.assertEqual(w.mesh_digest(),mesh_hash);self.assertEqual(w.cad_ref,cad);self.assertEqual(w.out,run);self.assertIs(w.grid,grid)
   self.assertEqual(r['geometry_hash'],sha_file(cad/'fluid.step'))
   p=w.project.folder/'studies'/m['id']
   for i,row in enumerate(rows,1):
    self.assertEqual(sha_file(p/f'grid-{i}'/'case.toml'),sha_file(p/'original-case.toml'))
    self.assertEqual(sha_file(p/f'grid-{i}'/'fluid.step'),r['geometry_hash'])
    self.assertTrue((p/f'grid-{i}'/'flow'/'fields.vtkhdf').is_file())
    self.assertTrue(row['mass_imbalance'] is not None);self.assertGreater(row['cells'],100)
   dp=next(q for q in r['quantities'] if q['quantity']=='pressure_drop.inlet_to_outlet')
   self.assertAlmostEqual(dp['medium_fine_relative'],abs(dp['values'][2]-dp['values'][1])/abs(dp['values'][2]))
   self.assertNotIn('gci',dp)
   print('CAD STUDY',[(x['target_mm'],x['cells'],x['iterations'],x['effective_h_mm'],x['cad_volume_error_pct']) for x in rows],dp,flush=True)
   with zipfile.ZipFile(io.BytesIO(w.study_archive())) as z:
    self.assertIsNone(z.testzip());self.assertIn('grid-3/fluid.msh',z.namelist());self.assertNotIn('grid-3/flow/fields.vtkhdf',z.namelist())
   self.assertEqual(w.study_field(3)[:8],b'\x89HDF\r\n\x1a\n')
   with self.assertRaises(ValueError):w.study_field(4)
   w2=Workbench(t,find_solver());self.assertEqual(w2.study_snapshot()['result'],r)
   w2.edit({'action':'solve','iterations':1500,'tolerance':1e-5});self.assertIsNone(w2.study_snapshot())
 def test_imported_step_study(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());p=Path('examples/transition.step')
   w.change_project({'action':'import','files':[{'name':p.name,'data':base64.b64encode(p.read_bytes()).decode()}],'units':'mm'})
   m=w.cad_meta();assign={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-6 else 'outlet' if abs(f['center_mm'][2]-200)<1e-6 else 'wall' for f in m['faces']}
   w.save_face_map({'assignments':assign,'fluid_confirmed':True})
   w.cad_start('mesh',{'mesh_size':12,'max_cells':100000,'assignments':assign,'fluid_confirmed':True});wait(w)
   names=[b[0] for b in w.quality_report['quality']['boundaries']]
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{n:{'type':{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n],'value':.06 if n=='inlet' else 0} for n in names}})
   w.start_cad_study({'sizes_mm':[18,12,8],'budget':100000,'algorithm':'hxt','threads':2})
   m=study_wait(w);self.assertTrue(m['result']['valid_for_comparison'],m);self.assertEqual(w.cad_meta()['assignments'],assign)
   print('Imported CAD study',[(x['target_mm'],x['cells'],x['converged']) for x in m['result']['solves']],flush=True)
 def test_relative_zero_and_invalid_comparison(self):
  rows=[]
  for i,n in enumerate([100,200,150]):
   rows.append({'cells':n,'effective_h_mm':(1/n)**(1/3),'boundaries':['inlet','outlet'],'converged':i!=2,'quantities':{'p':[1,2,0][i],'q':0}})
  r=cad_compare(rows,{},'hash');self.assertFalse(r['valid_for_comparison']);self.assertIsNone(r['quantities'][0]['medium_fine_relative']);self.assertIsNone(r['quantities'][1]['medium_fine_relative'])
if __name__=='__main__':unittest.main(verbosity=2)
