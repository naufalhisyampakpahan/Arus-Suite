import json,time,tempfile,unittest
from pathlib import Path
from arus.core import *
from arus.cad_worker import *
from arus.cad import surface_preview
from arus.server import Workbench

class CADTests(unittest.TestCase):
 def test_all_shapes(self):
  with tempfile.TemporaryDirectory() as tmp:
   for d in [{'shape':'box'},{'shape':'pipe'},{'shape':'elbow'},{'shape':'tank'},{'shape':'obstacle'},{'shape':'extrude','points':[[0,0],[100,0],[120,80],[30,110]],'height':150}]:
    f=Path(tmp)/d["shape"];f.mkdir();build(d,f)
    m=json.loads((f/"cad-meta.json").read_text());self.assertTrue(m["cad_valid"])
    self.assertAlmostEqual(m["volume_m3"],m["analytical_volume_m3"],places=10)
    self.assertTrue(surface_preview(f)["positions"])
    mesh({'mesh_size':25 if d['shape']=='tank' else 17,'max_cells':100000},f)
    m=json.loads((f/"cad-meta.json").read_text());self.assertTrue(m["mesh_cells"]>0);self.assertSetEqual(set(m["boundaries"]),{"inlet","outlet","wall"})
    s=Solver(find_solver());out=f/'quality';r=s.execute('mesh',f/'fluid.msh',out,2);self.assertEqual(r.returncode,0,r.stderr[-2000:])
    print(d['shape'],'volume',m['volume_m3'],'cells',m['mesh_cells'],flush=True)
 def test_input(self):
  with self.assertRaises(ValueError):dimensions({'shape':'elbow','diameter':100,'radius':5})
  with self.assertRaises(ValueError):dimensions({'shape':'extrude','points':[[0,0],[100,100],[0,100],[100,0]],'height':100})
 def test_workbench(self):
  with tempfile.TemporaryDirectory() as t:
   a=Workbench(t,find_solver());self.assertTrue(a.cad_status)
   def wait():
    start=time.monotonic()
    while a.phase=="running" and time.monotonic()-start<90:time.sleep(.2)
    self.assertEqual(a.phase,'done',list(a.logs)[-20:])
   a.cad_start('build',{'shape':'elbow'});wait();self.assertTrue(a.cad_meta()['cad_valid'])
   self.assertFalse(a.cad_meta()['mesh_ready'])
   with self.assertRaises(ValueError):a.start('flow',2)
   a.cad_start('mesh',{'mesh_size':17,'max_cells':100000});wait();self.assertTrue(a.cad_meta()['mesh_ready']);self.assertTrue(a.grid.GetNumberOfCells())
   a.start('flow',2);wait();self.assertTrue(a.result['solves'][-1]['converged'])
   old=a.project.folder.name
   a.change_project({'action':'new','name':'Another','template':'cavity'})
   a.change_project({'action':'open','id':old});self.assertTrue(a.cad_meta()['mesh_ready']);self.assertTrue(a.result['solves'][-1]['converged'])
   print('Elbow CAD -> mesh -> solve persistence PASS',flush=True)
if __name__=='__main__':unittest.main(verbosity=2)

