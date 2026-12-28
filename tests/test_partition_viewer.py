"""Native multi-block mesh and fields, not a fabricated solver output."""
import tempfile,time,unittest
from pathlib import Path
import h5py,numpy as np
from arus.server import Workbench
from arus.core import find_solver,Case
from arus.viewer import load_data,meta,geometry,checked_internal
from arus.post import probe
class PartitionViewer(unittest.TestCase):
    def test_real_native_multiblock(self):
        with tempfile.TemporaryDirectory() as t:
            w=Workbench(t,find_solver())
            w.edit({"action":"mesh_config","type":"hex","dimension":3,"cells":[48,40,36],"budget":100000,"refine":0,"grading":{}})
            w.edit({"action":"solve","iterations":1,"tolerance":1e-12})
            w.start("flow",2)
            for _ in range(500):
                if w.phase!="running":break
                time.sleep(.1)
            self.assertEqual(w.phase,"diagnostic",list(w.logs)[-6:])
            self.assertEqual(meta(w.grid)["cells"],69120);self.assertGreater(meta(w.grid)["partitions"],1)
            self.assertGreater(meta(w.grid)["ghost_cells_removed"],0)
            p=w.out/"fields.vtkhdf"
            from arus.native_dataset import _source_check
            with self.assertRaisesRegex(ValueError,"one native block"):_source_check(p,69120)
            with h5py.File(p) as h:
                d=h["VTKHDF/internal"];mask=d["CellData/vtkGhostType"][:]==0
                expected=d["CellData/pressure"][:][mask]
                self.assertEqual(int(mask.sum()),w.result["solves"][-1]["cells"])
                self.assertAlmostEqual(w.grid.GetCellData().GetArray("pressure").GetRange()[0],float(expected.min()))
                self.assertAlmostEqual(w.grid.GetCellData().GetArray("pressure").GetRange()[1],float(expected.max()))
            self.assertTrue(geometry(w.grid,"speed","slice")["positions"])
            self.assertIsNotNone(probe(w.grid,"speed",[.5,.25,.25])[0]["value"])
            self.assertEqual(sum(x["cells"] for x in w.zone_catalog()),69120)
            # Corrupt only a private copy of the native result; reject invalid local IDs.
            import shutil
            bad=Path(t)/"bad.vtkhdf";shutil.copy2(p,bad)
            with h5py.File(bad,"r+") as f:f["VTKHDF/internal/Connectivity"][0]=999999999
            with self.assertRaisesRegex(ValueError,"connectivity"):load_data(bad)
if __name__=="__main__":unittest.main()
