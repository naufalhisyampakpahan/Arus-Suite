"""Preserve exact original native geometry when opening advanced face mapping."""
import tempfile,unittest,hashlib,math
from arus.server import Workbench
from arus.core import find_solver
from tests.test_rigid_transform import wait
class PrepareMapping(unittest.TestCase):
 def test_original_primitive_exact_file_and_native_groups(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w);base=w.cad_ref;m=w.cad_meta();digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();old={k:digest(base/k) for k in ('fluid.step','fluid.stl','wall.step','wall.stl')}
   with self.assertRaises(ValueError):w.cad_start('map-boundaries',{'geometry_hash':'0'*64})
   w.cad_start('map-boundaries',{'geometry_hash':m['edge_hash']});wait(w);mapped=w.cad_ref;n=w.cad_meta();self.assertNotEqual(base,mapped);self.assertTrue(n['meshable']);self.assertTrue(n['wall_available']);self.assertTrue(n['preview_only']);self.assertEqual(n['operation'],'map_boundaries');self.assertEqual(n['boundary_mapping_proof']['face_count'],6);self.assertEqual(n['boundary_mapping_proof']['original_step_sha256'],old['fluid.step']);self.assertEqual(n['boundary_mapping_proof']['wall_step_sha256'],old['wall.step']);self.assertEqual({k:digest(mapped/k) for k in old},old);self.assertEqual({k:digest(base/k) for k in old},old);self.assertAlmostEqual(n['volume_m3'],.0004)
   self.assertEqual(list(n['draft_assignments'].values()).count('inlet'),1);self.assertEqual(list(n['draft_assignments'].values()).count('outlet'),1);self.assertFalse(n['draft_confirmed'])
   with self.assertRaises(ValueError):w.cad_start('map-boundaries',{'geometry_hash':n['geometry_hash']})
   assign={str(f['id']):'inlet_feed' if abs(f['center_mm'][0])<1e-6 else 'outlet_product' if abs(f['center_mm'][0]-100)<1e-6 else 'inlet_recycle' if abs(f['center_mm'][1])<1e-6 else 'wall' for f in n['faces']}
   w.save_face_map({'assignments':assign,'fluid_confirmed':True});w.cad_start('mesh',{'mesh_size':10,'max_cells':100000,'assignments':assign,'fluid_confirmed':True});wait(w);self.assertEqual(set(w.cad_meta()['boundaries']),set(assign.values()))
   print('NATIVE MAPPING primitive exact STEP+wall preserved, 6 faces, independently named mesh groups',w.cad_meta()['mesh_cells'],flush=True)
 def test_source_and_immutable_revision(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'pipe','diameter':50,'length':100});wait(w);old=w.cad_ref;m=w.cad_meta();w.cad_start('map-boundaries',{'geometry_hash':m['edge_hash']});wait(w);q=w.cad_meta();self.assertTrue(q['meshable']);self.assertEqual(len(q['faces']),3);self.assertEqual(list(q['draft_assignments'].values()).count('inlet'),1);self.assertEqual(list(q['draft_assignments'].values()).count('outlet'),1)
   w.select_cad_revision(str(old.relative_to(w.project.folder)));self.assertFalse(w.cad_meta().get('meshable'));self.assertTrue(w.cad_meta()['wall_available'])
