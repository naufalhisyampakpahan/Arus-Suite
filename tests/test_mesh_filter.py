"""Native mesh cell quality filtering, isolation and non-mutating inspection."""
import tempfile,time,unittest
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from arus.server import Workbench
from arus.core import find_solver

class MeshFilterTests(unittest.TestCase):
 def test_native_selection(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver())
   w.edit(dict(action='mesh_config',type='hex',dimension=3,cells=[8,8,8],refine=0,budget=10000,grading={'y':{'ratio':4,'symmetric':False}}))
   w.start('mesh',2)
   for _ in range(300):
    if w.phase!='running':break
    time.sleep(.1)
   self.assertEqual(w.phase,'done',list(w.logs)[-10:])
   report,g=w.inspection(True);values=vtk_to_numpy(g.GetCellData().GetArray('volume'))
   threshold=float(np.median(values));expected=int(np.count_nonzero(values<=threshold))
   self.assertGreater(expected,0);self.assertLess(expected,len(values))
   old=w.case_digest();base=w.view(dict(mesh_inspection=True,field='volume',mode='surface'))
   args=dict(mesh_inspection=True,field='volume',mode='surface',quality_filter=dict(field='volume',operator='le',threshold=threshold))
   v=w.view(args);self.assertEqual(v['selection']['matched_cells'],expected);self.assertEqual(v['selection']['total_cells'],512)
   self.assertEqual(v['bounds'],base['bounds']);self.assertEqual(v['range'],base['range']);self.assertTrue(v['positions'])
   self.assertEqual(w.case_digest(),old);self.assertIs(w.inspection(True)[1],g)
   full=w.view({**args,'quality_filter':dict(field='volume',operator='ge',threshold=0)})
   self.assertEqual(full['selection']['matched_cells'],512)
   empty=w.view({**args,'quality_filter':dict(field='volume',operator='le',threshold=0)})
   self.assertEqual(empty['selection']['matched_cells'],0);self.assertEqual(empty['positions'],[]);self.assertEqual(empty['bounds'],base['bounds'])
   sliced=w.view({**args,'mode':'slice','axis':'y','position':.25})
   self.assertAlmostEqual(sliced['slice'],base['bounds'][2]+.25*(base['bounds'][3]-base['bounds'][2]))
   for invalid in [dict(field='pressure',operator='le',threshold=0),dict(field='volume',operator='eq',threshold=0),dict(field='volume',operator='le',threshold=float('nan')),dict(field='volume',operator='le',threshold=True),{}]:
    with self.assertRaises(ValueError):w.view({**args,'quality_filter':invalid})
   print('Native volume filter',expected,'of',len(values),'threshold',threshold,flush=True)
 def test_quality_selection_single_component_and_nonfinite(self):
  from vtkmodules.vtkCommonDataModel import vtkUnstructuredGrid
  from vtkmodules.vtkCommonCore import vtkPoints
  from vtkmodules.util.numpy_support import numpy_to_vtk,vtk_to_numpy
  from arus.mesh_tools import quality_selection
  from vtkmodules.vtkCommonDataModel import vtkVertex
  grid=vtkUnstructuredGrid();p=vtkPoints()
  for i in range(5):p.InsertNextPoint(i,0,0)
  grid.SetPoints(p)
  for i in range(5):
   c=vtkVertex();c.GetPointIds().SetId(0,i);grid.InsertNextCell(c.GetCellType(),c.GetPointIds())
  a=numpy_to_vtk(np.array([.3,.4,.4,.5,np.nan]));a.SetName('skewness');grid.GetCellData().AddArray(a)
  for op,expected in [('le',[0,1,2]),('ge',[1,2,3])]:
   ids,s=quality_selection(grid,dict(field='skewness',operator=op,threshold=.4))
   self.assertEqual(ids.tolist(),expected);self.assertEqual(s['nonfinite_cells'],1);self.assertEqual(s['total_cells'],5)
  self.assertTrue(np.isnan(vtk_to_numpy(a)[4]))
  with self.assertRaises(ValueError):quality_selection(grid,dict(field='volume',operator='ge',threshold=0))
