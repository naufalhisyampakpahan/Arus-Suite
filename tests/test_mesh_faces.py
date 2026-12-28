"""Exact Gmsh STEP surface identity and actual selected-face boundary sizing."""
import tempfile,time,unittest
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver,Case
from arus.mesh_candidates import plan

def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
class MeshFaces(unittest.TestCase):
 def test_native_selected_face_and_scope(self):
  import gmsh,numpy as np
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rows=[{'z_mm':z,'cx_mm':0,'cy_mm':0,'width_mm':80,'depth_mm':60} for z in [0,100]];w.cad_start('build',{'shape':'loft_stations','profile_type':'rectangle','plane':'XY','stations':rows});wait(w);m=w.cad_meta();cat=w.cad_mesh_face_catalogue();self.assertEqual(cat['geometry_hash'],m['geometry_hash']);face=next(f['id'] for f in cat['faces'] if abs(f['center_mm'][0]-40)<1e-6);assign=m['draft_assignments'];base={'mesh_size':12,'max_cells':100000,'fluid_confirmed':True,'assignments':assign};w.cad_start('mesh',base);wait(w);w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}});source=w.cad_ref;prior_phase=w.phase;physics=Case(w.project.case).doc.unwrap();n=w.cad_meta()['mesh_cells']
   gmsh.initialize()
   try:
    gmsh.open(str(source/'fluid.msh'));tags,_=gmsh.model.mesh.getElementsByType(2,face);before=np.asarray(gmsh.model.mesh.getElementQualities(tags,'volume'));mean=float(before.mean())
   finally:gmsh.finalize()
   rule={'geometry_hash':cat['geometry_hash'],'face_ids':[face],'ratio':.45,'distance_mm':12}
   for bad in ({'geometry_hash':'0'*64},{'face_ids':[]},{'face_ids':[face,face]},{'face_ids':[99999]},{'ratio':1},{'distance_mm':0}):
    with self.subTest(bad=bad),self.assertRaises(ValueError):w.cad_start('mesh',{**base,'local_faces':{**rule,**bad}})
    self.assertEqual(w.cad_ref,source);self.assertEqual(w.phase,prior_phase)
   w.cad_start('mesh',{**base,'local_faces':rule});wait(w);m=w.cad_meta();stats=m['mesh_face_stats'];self.assertEqual(m['mesh_controls']['local_faces'],rule);self.assertGreater(m['mesh_cells'],n);self.assertGreater(stats['selected_triangles'],len(before));self.assertLess(stats['selected_mean_triangle_area_m2'],mean);self.assertEqual(stats['faces'][0]['face_id'],face);self.assertAlmostEqual(stats['faces'][0]['total_area_m2'],.006,places=9);self.assertEqual(Case(w.project.case).doc.unwrap()['boundary'],physics['boundary'])
   candidates=plan(Case(w.project.case),m,100000);self.assertTrue(all(x['args']['local_faces']==rule for x in candidates['candidates']));w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   w.cad_start('mesh',{**base,'local_faces':rule,'local_group':'inlet','local_ratio':.6,'local_distance_mm':10,'local_box':{'bounds_mm':[-20,20,-15,15,30,70],'ratio':.55,'transition_mm':6}});wait(w);self.assertIn('mesh_face_stats',w.cad_meta());self.assertIn('mesh_region_stats',w.cad_meta())
   w.cad_start('mesh',base);wait(w);self.assertNotIn('mesh_face_stats',w.cad_meta());self.assertNotIn('local_faces',w.cad_meta()['mesh_controls'])
   print('FACE NATIVE AREA',n,len(before),mean,m['mesh_cells'],stats,flush=True)
