"""Native Gmsh local size box, bounded parameters and workflow preservation."""
import tempfile,time,unittest,math
from arus.server import Workbench
from arus.core import Case,find_solver
from arus.cad_worker import mesh_box_config,mesh_boxes_config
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

 def test_multiple_native_regions(self):
  from arus.mesh_candidates import plan
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.cad_start("build",{"shape":"box","length":100,"width":80,"height":50});wait(w)
   r1={"bounds_mm":[10,60,15,65,10,40],"ratio":.4,"transition_mm":8}
   r2={"bounds_mm":[40,90,15,65,10,40],"ratio":.55,"transition_mm":6}
   boxes=[r1,r2];meta=w.cad_meta();before=w.cad_ref
   for invalid in ({"local_boxes":[]},{"local_boxes":boxes*2},{"local_boxes":[r1,None]},{"local_boxes":boxes,"local_box":r1},{"local_boxes":[r1,{**r2,"bounds_mm":[120,150,0,10,0,20]}]}):
    with self.assertRaises(ValueError):w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,**invalid})
    self.assertEqual(w.cad_ref,before);self.assertEqual(w.phase,"done")
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000});wait(w);base=w.cad_meta()["mesh_cells"];physics=Case(w.project.case).doc.unwrap()
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,"local_boxes":boxes,"local_group":"inlet","local_ratio":.6,"local_distance_mm":10});wait(w)
   m=w.cad_meta();stats=m["mesh_regions_stats"];self.assertEqual(m["mesh_controls"]["local_boxes"],boxes);self.assertGreater(m["mesh_cells"],base)
   self.assertEqual(stats["total_cells"],m["mesh_cells"]);self.assertEqual(len(stats["regions"]),2);self.assertGreater(stats["overlap_cells"],0)
   self.assertEqual(stats["union_cells"],sum(r["inside_cells"] for r in stats["regions"])-stats["overlap_cells"])
   for r in stats["regions"]:
    self.assertGreater(r["inside_cells"],0);self.assertEqual(r["inside_cells"]+r["outside_cells"],m["mesh_cells"]);self.assertLess(r["mean_inside_volume_m3"],r["mean_outside_volume_m3"])
   self.assertEqual(Case(w.project.case).doc.unwrap()["boundary"],physics["boundary"])
   study=plan(Case(w.project.case),m,100000);self.assertTrue(all(row["args"]["local_boxes"]==boxes for row in study["candidates"]))
   three=boxes+[{"bounds_mm":[30,70,10,40,5,30],"ratio":.65,"transition_mm":10}]
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000,"local_boxes":three});wait(w)
   r=w.cad_meta()["mesh_regions_stats"];self.assertEqual(len(r["regions"]),3);self.assertTrue(all(x["inside_cells"]>0 for x in r["regions"]));self.assertLessEqual(r["union_cells"],r["total_cells"]);self.assertLessEqual(r["overlap_cells"],r["union_cells"])
   w.cad_start("mesh",{"mesh_size":12,"max_cells":100000});wait(w);self.assertNotIn("mesh_regions_stats",w.cad_meta())
   print("MULTI NATIVE REGIONS",base,m["mesh_cells"],stats,flush=True)
