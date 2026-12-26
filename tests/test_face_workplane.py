import math,tempfile,time,unittest
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver
def wait(w,ok=True):
 for _ in range(300):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase==('done' if ok else 'error'),list(w.logs)[-20:]
class FaceWorkplane(unittest.TestCase):
 def test_planar_join_cut_and_stale(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver())
   w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w)
   old=w.cad_ref;catalog=w.cad_workplanes();rows=catalog['faces'];self.assertEqual(len(rows),6)
   top=next(x for x in rows if x['normal'][2]>.99)
   args=dict(operation='face_extrude',face_id=top['id'],face_hash=catalog['face_hash'],mode='join',profile=dict(shape='extrude',points=[[-10,-15],[10,-15],[10,15],[-10,15]],height=20))
   w.cad_start('feature',args);wait(w)
   self.assertEqual(w.cad_meta()['operation'],'face_extrude');self.assertAlmostEqual(w.cad_meta()['volume_m3'],.000412,places=10);self.assertTrue(old.exists())
   self.assertFalse(w.cad_meta()['parametric_history']['replayable'])
   with self.assertRaises(ValueError):w.cad_start('feature',args)
   w.select_cad_revision(str(old.relative_to(w.project.folder)));catalog=w.cad_workplanes();self.assertEqual(catalog['face_hash'],args['face_hash'])
   args['mode']='cut';w.cad_start('feature',args);wait(w);self.assertAlmostEqual(w.cad_meta()['volume_m3'],.000388,places=10)
   w.select_cad_revision(str(old.relative_to(w.project.folder)))
   invalid={**args,'profile':dict(shape='circle_extrude',cx=500,cy=500,radius=10,height=20)}
   w.cad_start('feature',invalid);wait(w,False);self.assertEqual(w.cad_ref,old);self.assertTrue(any('footprint' in x for x in w.logs),list(w.logs))
 def test_rotated_plane_exact(self):
  import cadquery as cq
  from arus.cad_worker import workplane_catalogue, face_extrusion
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'fluid.step';s=cq.Solid.makeBox(100,80,50).rotate((0,0,0),(0,1,0),33)
   cq.exporters.export(cq.Workplane(obj=s),str(p))
   rows,digest,_=workplane_catalogue(p,True)
   f=next(x for x in rows if x['normal'][0]>.4 and x['normal'][2]>.7)
   a,tool,args=face_extrusion(p,dict(face_id=f['id'],face_hash=digest,mode='join',profile=dict(shape='circle_extrude',cx=0,cy=0,radius=10,height=20)))
   joined=a.fuse(tool).clean();self.assertAlmostEqual(joined.Volume()-a.Volume(),math.pi*100*20,places=5);self.assertTrue(joined.isValid())
   self.assertEqual(args['face_id'],f['id'])
 def test_annular_face_hole_and_negative_normal(self):
  import cadquery as cq
  from arus.cad_worker import workplane_catalogue,face_extrusion
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'fluid.step';solid=cq.Workplane('XY').circle(50).circle(20).extrude(40)
   cq.exporters.export(solid,str(p));rows,digest,_=workplane_catalogue(p,True)
   bottom=next(r for r in rows if r['planar'] and r['normal'][2]<-.99)
   cylindrical=next(r for r in rows if not r['planar'])
   args=dict(face_id=bottom['id'],face_hash=digest,mode='cut',profile=dict(shape='circle_extrude',cx=0,cy=0,radius=5,height=10))
   with self.assertRaisesRegex(ValueError,'footprint'):face_extrusion(p,args)
   with self.assertRaisesRegex(ValueError,'planar'):face_extrusion(p,{**args,'face_id':cylindrical['id']})
   args['profile']['cx']=35
   a,tool,_=face_extrusion(p,args);cut=a.cut(tool).clean()
   self.assertTrue(cut.isValid());self.assertAlmostEqual(a.Volume()-cut.Volume(),math.pi*25*10,places=5)
 def test_join_remesh_and_native_flow(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver())
   w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w)
   c=w.cad_workplanes();top=next(x for x in c['faces'] if x['normal'][2]>.99)
   w.cad_start('feature',dict(operation='face_extrude',face_id=top['id'],face_hash=c['face_hash'],mode='join',profile=dict(shape='extrude',points=[[-10,-15],[10,-15],[10,15],[-10,15]],height=20)));wait(w)
   m=w.cad_meta();self.assertEqual(len(m['faces']),11)
   assign={str(f['id']):'inlet' if abs(f['center_mm'][0])<1e-6 else 'outlet' if abs(f['center_mm'][0]-100)<1e-6 else 'wall' for f in m['faces']}
   w.cad_start('mesh',dict(mesh_size=12,max_cells=50000,fluid_confirmed=True,assignments=assign));wait(w)
   q=w.snapshot()['quality_report']['quality'];self.assertGreater(q['cells'],0);self.assertEqual(q['negative_volumes'],0);self.assertEqual(q['inverted_faces'],0)
   self.assertAlmostEqual(q['total_volume'],.000412,places=10)
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.05},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}})
   w.start('flow',2);wait(w)
   self.assertTrue(w.result['solves'][-1]['converged'])
   self.assertTrue(w.view({'field':'speed','mode':'slice','axis':'z','position':.5})['positions'])
   sol=w.result['solves'][-1]
   print('Face join native mesh/solve',q['cells'],q['total_volume'],sol['iterations'],sol['mass_imbalance'],sol.get('remediation'),flush=True)
