import tempfile,unittest
from arus.server import Workbench
from arus.core import find_solver
class AxisConstraintTests(unittest.TestCase):
 def test_save_and_reject_invalid_constraint_contract(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   d={"mode":"polygon","points":[[0,0],[50,0],[50,30],[0,30]],"closed":True,
      "height":30,"snap":5,"constraints":[{"kind":"horizontal","edge":0},
      {"kind":"vertical","edge":1},{"kind":"fixed","vertex":0,"position":[0,0]}]}
   w.save_sketch(d);saved=w.sketch_draft();self.assertEqual(saved["constraints"],d["constraints"])
   for bad in (
    {"constraints":[{"kind":"vertical","edge":0}]},
    {"constraints":[{"kind":"horizontal","edge":0},{"kind":"vertical","edge":0}]},
    {"constraints":[{"kind":"fixed","vertex":0,"position":[1,0]}]},
    {"constraints":[{"kind":"horizontal","edge":4}]},
    {"constraints":[{"kind":"fixed","vertex":True,"position":[0,0]}]},
    {"constraints":[{"kind":"tangent","edge":0}]},
    {"closed":False},
    {"constraints":"invalid"}):
    with self.subTest(bad=bad),self.assertRaises(ValueError):w.save_sketch({**d,**bad})
    self.assertEqual(w.sketch_draft(),saved)
