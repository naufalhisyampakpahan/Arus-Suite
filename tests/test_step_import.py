import tempfile,time,base64,unittest,json
from pathlib import Path
from arus.server import Workbench
from arus.core import ROOT,find_solver
from arus.cad import surface_preview
from arus.bundle import export_bundle
def entry(p):
 p=Path(p);return {"name":p.name,"data":base64.b64encode(p.read_bytes()).decode()}
def wait(w):
 for _ in range(400):
  if w.phase!='running':break
  time.sleep(.15)
 assert w.phase=='done',list(w.logs)[-10:]
class StepImportTests(unittest.TestCase):
 def test_import_solve_roundtrip(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest("Optional CAD unavailable")
   w.change_project({'action':'import','files':[entry(ROOT/'examples/transition.step')]})
   m=w.cad_meta();self.assertTrue(m['meshable']);self.assertEqual(len(m['faces']),6)
   v=surface_preview(w.cad_ref);self.assertEqual(len(v['positions']),9*len(v['face_tags']))
   self.assertEqual(set(v['face_tags']),set(f['id'] for f in m['faces']))
   self.assertRaises(ValueError,w.cad_start,'mesh',{'mesh_size':12})
   assign={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-6 else 'outlet' if abs(f['center_mm'][2]-200)<1e-6 else 'wall' for f in m['faces']}
   self.assertRaises(ValueError,w.cad_start,'mesh',{'mesh_size':12,'fluid_confirmed':True,'assignments':{'99':'inlet'}})
   w.cad_start('mesh',{'mesh_size':12,'max_cells':180000,'fluid_confirmed':True,'assignments':assign});wait(w)
   self.assertGreater(w.grid.GetNumberOfCells(),0)
   self.assertEqual(set(x[0] for x in w.quality_report['quality']['boundaries']),{'inlet','outlet','wall'})
   self.assertRaises(ValueError,w.start,'flow',2)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}})
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   z=export_bundle(w.project.case)
   w.change_project({'action':'import','files':[{'name':'roundtrip.zip','data':base64.b64encode(z).decode()}]})
   self.assertTrue(w.cad_meta()['mesh_ready']);self.assertEqual(w.cad_meta()['assignments'],assign)
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
 def test_multisolid_not_solved(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(Path(t)/'projects',find_solver())
   if not w.cad_status:self.skipTest("Optional CAD unavailable")
   import cadquery as cq
   a=cq.Solid.makeBox(100,50,70);b=cq.Solid.makeBox(30,30,30,cq.Vector(200,0,0))
   compound=cq.Compound.makeCompound([a,b]);p=Path(t)/'assembly.step';cq.exporters.export(cq.Workplane(obj=compound),str(p))
   w.change_project({'action':'import','files':[entry(p)]})
   self.assertFalse(w.cad_meta()['meshable']);self.assertTrue(w.cad_meta()['preview_only']);self.assertRaises(ValueError,w.cad_start,'mesh',{'mesh_size':17})
if __name__=='__main__':unittest.main(verbosity=2)
