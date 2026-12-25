import base64,io,zipfile,tempfile,unittest,time
from pathlib import Path
from arus.bundle import imported_zip,export_bundle
from arus.core import ROOT,Solver,find_solver
from arus.cad import surface_preview
from arus.server import Workbench

def entry(p,name=None):
 p=Path(p);return {"name":name or p.name,"data":base64.b64encode(p.read_bytes()).decode()}
def wait(w):
 start=time.monotonic()
 while w.phase=='running' and time.monotonic()-start<60:time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class ImportTests(unittest.TestCase):
 def test_bundle_roundtrip(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());c=ROOT/'examples/elbow/case.toml'
   w.change_project({'action':'import','files':[{'name':'case.zip','data':base64.b64encode(export_bundle(c)).decode()}]})
   self.assertTrue(w.cad_meta()['mesh_ready']);self.assertTrue(surface_preview(w.cad_ref)['positions'])
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
 def test_toml_mesh_both_orders_and_missing(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base=ROOT/'examples/elbow';case=entry(base/'case.toml');mesh=entry(base/'fluid.msh')
   for files in ([case,mesh],[mesh,case]):
    w.change_project({'action':'import','files':files});w.start('mesh',2);wait(w);self.assertEqual(w.grid.GetNumberOfCells(),7056)
   old=w.project.case
   with self.assertRaisesRegex(ValueError,'Mesh file not found'):w.change_project({'action':'import','files':[case]})
   self.assertEqual(w.project.case,old)
 def test_mesh_only_and_stl(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());base=ROOT/'examples/elbow'
   w.change_project({'action':'import','files':[entry(base/'fluid.msh')]});w.start('mesh',2);wait(w);self.assertEqual(w.grid.GetNumberOfCells(),7056)
   with self.assertRaises(ValueError):w.start('flow',2)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.075},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   w.change_project({'action':'import','files':[entry(base/'fluid.stl')],'units':'mm'})
   self.assertTrue(w.cad_meta()['preview_only']);self.assertTrue(surface_preview(w.cad_ref)['positions'])
   self.assertAlmostEqual(w.cad_meta()['bounds_m'][1],.5,places=3)
   with self.assertRaises(ValueError):w.start('flow',2)
 def test_zip_traversal_and_duplicates(self):
  for names in (['../escape.toml'],['a/A.toml','a/a.toml'],['CON.toml']):
   with tempfile.TemporaryDirectory() as t:
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
     for n in names:z.writestr(n,'case_format="0.6"')
    with self.assertRaises(ValueError):imported_zip(b.getvalue(),Path(t)/'import')
 def test_step_if_available(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest('Optional CAD worker unavailable')
   w.change_project({'action':'import','files':[entry(ROOT/'examples/elbow/fluid.step')]})
   self.assertTrue(w.cad_meta()['preview_only']);self.assertTrue(surface_preview(w.cad_ref)['positions'])
   with self.assertRaises(ValueError):w.cad_start('mesh',{'mesh_size':17})
if __name__=='__main__':unittest.main(verbosity=2)
