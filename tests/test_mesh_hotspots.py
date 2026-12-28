"""Exact native selected cell face-connected components and source guard."""
import tempfile,unittest,time,math,hashlib
import vtk
from arus.server import Workbench
from arus.core import find_solver
from arus.mesh_hotspots import clusters
from tests.test_rigid_transform import wait
Q={'field':'volume','operator':'le','threshold':.0004,'limit':5}
SEG=[{'to':.05,'cells':4,'ratio':4},{'to':.45,'cells':8,'ratio':1},{'to':.5,'cells':4,'ratio':.25}]
def graded(w):
 w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.edit({'action':'mesh_segments','axis':'y','segments':SEG,'budget':20000});w.start('mesh',2);wait(w)
class MeshHotspots(unittest.TestCase):
 def test_native_two_distinct_wall_bands(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());graded(w);old=w.revision();p=w.inspection_source()/'mesh.vtkhdf';before=hashlib.sha256(p.read_bytes()).hexdigest();r=w.mesh_hotspots(Q)
   self.assertEqual((r['total_cells'],r['matched_cells'],r['component_count']),(768,288,2));a,b=r['listed'];self.assertEqual((a['cells'],b['cells']),(144,144));self.assertAlmostEqual(a['bounds_m'][3],.028039457532063966);self.assertAlmostEqual(b['bounds_m'][2],.47196054246793606);self.assertEqual(r['mesh_file_sha256'],before);self.assertEqual(w.revision(),old);self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),before)
   self.assertAlmostEqual(sum(c['signed_volume_m3'] for c in r['listed']),r['signed_volume_m3']);only=w.mesh_hotspots({**Q,'limit':1});self.assertEqual(only['omitted_cells'],144);self.assertEqual(only['omitted_components'],1)
   empty=w.mesh_hotspots({**Q,'threshold':-1});self.assertEqual(empty['component_count'],0);self.assertEqual(empty['listed'],[])
   w.edit({'action':'mesh_segments','axis':'y','segments':[],'budget':20000})
   with self.assertRaises(ValueError):w.mesh_hotspots(Q)
   print('NATIVE HOTSPOTS 768 grid, 288 selected, two 144-cell bands',a['bounds_m'],b['bounds_m'],flush=True)
 def test_full_face_not_edge_adjacency(self):
  g=vtk.vtkUnstructuredGrid();p=vtk.vtkPoints();known={}
  for o in [(0,0,0),(1,0,0),(2,1,0)]:
   ids=vtk.vtkIdList()
   for d in [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]:
    q=tuple(a+b for a,b in zip(o,d));known.setdefault(q,p.InsertNextPoint(*q) if q not in known else known[q]);ids.InsertNextId(known[q])
   g.InsertNextCell(vtk.VTK_HEXAHEDRON,ids)
  g.SetPoints(p)
  for name,val in [('volume',1),('skewness',.9)]:
   a=vtk.vtkDoubleArray();a.SetName(name);[a.InsertNextValue(val) for _ in range(3)];g.GetCellData().AddArray(a)
  r=clusters(g,{'field':'skewness','operator':'ge','threshold':.9,'limit':5});self.assertEqual(r['component_count'],2);self.assertEqual([x['cells'] for x in r['listed']],[2,1]);self.assertEqual(r['absolute_volume_m3'],3)
  for bad in [{**Q,'limit':0},{**Q,'threshold':float('nan')},{**Q,'operator':'bad'}]:
   with self.assertRaises(ValueError):clusters(g,bad)
