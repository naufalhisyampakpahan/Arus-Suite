import json,math,tempfile,time,unittest
from pathlib import Path
from arus.cad_worker import build,dimensions,replay
from arus.server import Workbench
from arus.core import find_solver
def wait(w):
    for _ in range(500):
        if w.phase!="running":return
        time.sleep(.1)
    raise AssertionError("Operation timed out")
class ParametricCad(unittest.TestCase):
    def test_nested_circles_and_loft(self):
        base={"shape":"extrude","points":[[0,0],[100,0],[100,60],[0,60]],"height":30,"plane":"YZ","offset":10,
              "holes":[{"x":20,"y":20,"radius":5},{"x":80,"y":40,"radius":8}]}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);build(base,p);m=json.loads((p/"cad-meta.json").read_text())
            self.assertAlmostEqual(m["volume_m3"],(6000-math.pi*(25+64))*30e-9,places=10)
            self.assertEqual(m["caps_mm"]["inlet"],[0,10])
            for holes in ([{"x":1,"y":20,"radius":5}],[{"x":20,"y":20,"radius":5},{"x":24,"y":20,"radius":5}]):
                with self.assertRaises(ValueError):dimensions({**base,"holes":holes})
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);build({"shape":"loft_rect","width1":100,"depth1":80,"width2":50,"depth2":40,"height":100,"shift_x":20,"shift_y":10},p)
            self.assertAlmostEqual(json.loads((p/"cad-meta.json").read_text())["volume_m3"],100*(8000+4000+2000)/3*1e-9)
    def test_revision_rebuild_and_mesh(self):
        with tempfile.TemporaryDirectory() as t:
            w=Workbench(t,find_solver())
            w.cad_start("build",{"shape":"box","length":100,"width":80,"height":50,"wall":4});wait(w);self.assertEqual(w.phase,"done")
            w.cad_start("feature",{"operation":"hole_pattern","x":20,"y":20,"radius":5,"nx":2,"ny":2,"sx":50,"sy":40});wait(w);self.assertEqual(w.phase,"done",list(w.logs)[-4:])
            old=w.cad_ref;digest=(old/"fluid.step").read_bytes();h=w.cad_meta()["parametric_history"]
            h["base"]["height"]=70;h["steps"][0]["radius"]=6
            w.cad_start("replay",h);wait(w);self.assertEqual(w.phase,"done",list(w.logs)[-4:])
            self.assertNotEqual(w.cad_ref,old);self.assertEqual((old/"fluid.step").read_bytes(),digest)
            m=w.cad_meta();self.assertAlmostEqual(m["volume_m3"],(100*80-4*math.pi*36)*70e-9)
            self.assertFalse(m["mesh_ready"])
            good=w.cad_ref;bad=json.loads(json.dumps(h));bad["steps"][0]["x"]=1000
            w.cad_start("replay",bad);wait(w);self.assertEqual(w.phase,"error");self.assertEqual(w.cad_ref,good)
            assign={str(f["id"]):"inlet" if abs(f["center_mm"][2])<1e-6 else "outlet" if abs(f["center_mm"][2]-70)<1e-6 else "wall" for f in m["faces"]}
            w.cad_start("mesh",{"mesh_size":10,"max_cells":180000,"fluid_confirmed":True,"assignments":assign});wait(w)
            self.assertEqual(w.phase,"done",list(w.logs)[-8:]);self.assertGreater(w.snapshot()["quality_report"]["quality"]["cells"],0)
if __name__=="__main__":unittest.main()
