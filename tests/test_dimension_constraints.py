import tempfile, unittest
from arus.server import Workbench
from arus.core import find_solver
class DimensionConstraints(unittest.TestCase):
 def test_persistence_and_fail_closed(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   d={"mode":"polygon","points":[[0,0],[60,0],[60,50],[0,50]],"closed":True,"height":30,"snap":5,
      "constraints":[{"kind":"horizontal","edge":0},{"kind":"vertical","edge":1},{"kind":"horizontal","edge":2},{"kind":"vertical","edge":3},{"kind":"fixed","vertex":0,"position":[0,0]},{"kind":"length","edge":0,"delta":60},{"kind":"length","edge":1,"delta":50},{"kind":"length","edge":2,"delta":-60}]}
   w.save_sketch(d); saved=w.sketch_draft();self.assertEqual(saved["constraints"],d["constraints"])
   # The server must reject malformed values, wrong offsets, missing prerequisites, and duplicates without changing the draft.
   for i,bad in enumerate([d["constraints"]+[{"kind":"length","edge":0,"delta":60}],
       [v for v in d["constraints"] if v!={"kind":"horizontal","edge":0}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":-59}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":-60+5e-8}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":60}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":True}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":float("nan")}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":"-60"}],
       d["constraints"][:-1]+[{"kind":"length","edge":2,"delta":-60,"axis":"x"}]]):
    with self.subTest(i=i),self.assertRaises(ValueError):w.save_sketch({**d,"constraints":bad})
    self.assertEqual(w.sketch_draft(),saved)
