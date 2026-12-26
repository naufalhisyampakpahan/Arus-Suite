import tempfile,math,json,unittest
from pathlib import Path
from arus.cad_worker import build,mesh,dimensions
class Curves(unittest.TestCase):
 def test_exact_arc_ellipse_slot(self):
    cases=[
    ({"shape":"curve_extrude","start":[0,0],"segments":[{"kind":"bezier","c1":[0,20],"c2":[40,20],"end":[40,0]},{"kind":"line","end":[0,0]}],"height":30},480*30e-9),
    ({"shape":"curve_extrude","start":[0,0],"segments":[{"kind":"line","end":[40,0]},{"kind":"arc","mid":[50,10],"end":[40,20]},{"kind":"line","end":[0,20]}],"height":30},(800+math.pi*100/2)*30e-9),
    ({"shape":"ellipse_extrude","rx":40,"ry":25,"height":50},math.pi*40*25*50e-9),
    ({"shape":"slot_extrude","length":80,"width":30,"height":50,"angle":30},((80-30)*30+math.pi*15**2)*50e-9)]
    for case,exact in cases:
      with self.subTest(case=case["shape"]),tempfile.TemporaryDirectory() as t:
       p=Path(t);build(case,p);m=json.loads((p/"cad-meta.json").read_text());self.assertAlmostEqual(m["volume_m3"],exact,places=10)
       mesh({"mesh_size":10,"max_cells":20000},p)
       m=json.loads((p/"cad-meta.json").read_text());self.assertGreater(m["mesh_cells"],0)
 def test_bad_arc(self):
    with self.assertRaisesRegex(ValueError,"collinear"):
       dimensions({"shape":"curve_extrude","start":[0,0],"segments":[{"kind":"arc","mid":[10,0],"end":[20,0]},{"kind":"line","end":[20,20]}],"height":30})
if __name__=="__main__":unittest.main()
