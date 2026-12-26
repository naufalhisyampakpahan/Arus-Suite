"""Native Gmsh local size box, bounded parameters and workflow preservation."""
import tempfile,time,unittest,math
from arus.server import Workbench
from arus.core import Case,find_solver
from arus.cad_worker import mesh_box_config
def wait(w):
 for _ in range(700):
  if w.phase!="running":break
  time.sleep(.1)
 assert w.phase=="done",list(w.logs)[-15:]
class MeshRegionTests(unittest.TestCase):
 def test_box_contract(self):
  meta={"bounds_m":[0,.1,0,.08,0,.05]}
  good={"bounds_mm":[25,75,20,60,10,40],"ratio":.4,"transition_mm":10}
  self.assertEqual(mesh_box_config({"local_box":good},meta),good)
  self.assertIsNone(mesh_box_config({},meta))
  for bad in ({"bounds_mm":[75,25,20,60,10,40]},{"bounds_mm":[120,150,20,60,10,40]},{"bounds_mm":[0,10,0,10,float("nan"),20]},{"ratio":.2},{"ratio":1},{"transition_mm":-1},{"unexpected":1}):
   with self.subTest(bad=bad),self.assertRaises(ValueError):mesh_box_config({"local_box":{**good,**bad}},meta)
 def test_native_region_remesh(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start("build",{"shape":"box","length":100,"width":80,"height":50});wait(w)
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000});wait(w)
   base=w.cad_meta()["mesh_cells"];original=Case(w.project.case).doc.unwrap()
   box={"bounds_mm":[25,75,20,60,10,40],"ratio":.4,"transition_mm":8}
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,"local_box":box});wait(w)
   m=w.cad_meta();stats=m["mesh_region_stats"]
   self.assertGreater(m["mesh_cells"],base)
   self.assertEqual(m["mesh_controls"]["local_box"],box)
   self.assertEqual(m["mesh_controls"]["max_cells"],100000)
   self.assertEqual(stats["inside_cells"]+stats["outside_cells"],m["mesh_cells"])
   self.assertGreater(stats["inside_cells"],0)
   self.assertGreater(stats["outside_cells"],0)
   self.assertLess(stats["mean_inside_volume_m3"],stats["mean_outside_volume_m3"])
   self.assertEqual(Case(w.project.case).doc.unwrap()["fluid"],original["fluid"])
   self.assertEqual(Case(w.project.case).doc.unwrap()["boundary"],original["boundary"])
   old=w.cad_ref
   with self.assertRaises(ValueError):
    w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,"local_box":{**box,"bounds_mm":[150,180,0,20,0,20]}})
   self.assertEqual(w.cad_ref,old)
   # Compound native field also preserves the user-defined inlet refinement.
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,"local_box":box,"local_group":"inlet","local_ratio":.6,"local_distance_mm":10});wait(w)
   self.assertEqual(w.cad_meta()["mesh_controls"]["local_group"],"inlet")
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000});wait(w)
   self.assertNotIn("mesh_region_stats",w.cad_meta())
   self.assertNotIn("local_box",w.cad_meta()["mesh_controls"])
   print("Region actual baseline/refined",base,m["mesh_cells"],stats,flush=True)
