import json
import math
from pathlib import Path
import tempfile
import unittest

from arus.cad_worker import build,mesh,dimensions

class PlanesTests(unittest.TestCase):
    def test_planes_geometry_and_mesh(self):
        for plane,bounds,axis in (
            ("XY",[0,.04,0,.02,.015,.045],2),
            ("YZ",[.015,.045,0,.04,0,.02],0),
            ("XZ",[0,.04,-.045,-.015,0,.02],1)):
            with self.subTest(plane=plane), tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)
                build({"shape":"extrude","points":[[0,0],[40,0],[40,20],[0,20]],
                      "height":30,"plane":plane,"offset":15},folder)
                info=json.loads((folder/"cad-meta.json").read_text())
                self.assertAlmostEqual(info["volume_m3"],.000024)
                for a,b in zip(info["bounds_m"],bounds):self.assertAlmostEqual(a,b)
                self.assertEqual(info["caps_mm"]["inlet"][0],axis)
                mesh({"mesh_size":10,"max_cells":20000},folder)
                m=json.loads((folder/"cad-meta.json").read_text())
                self.assertGreater(m["mesh_cells"],0)
                self.assertTrue((folder/"fluid.msh").is_file())
    def test_circles_and_invalid_plane(self):
        for plane in ("XY","YZ","XZ"):
            with tempfile.TemporaryDirectory() as tmp:
                build({"shape":"circle_extrude","cx":5,"cy":10,"radius":8,"height":20,"plane":plane,"offset":-15},Path(tmp))
                self.assertAlmostEqual(json.loads(Path(tmp,"cad-meta.json").read_text())["volume_m3"],math.pi*64*20e-9)
        for patch in ({"plane":"bad"},{"offset":1001},{"offset":float("nan")}):
            with self.assertRaises(ValueError):dimensions({"shape":"circle_extrude",**patch})

if __name__=="__main__":unittest.main()
