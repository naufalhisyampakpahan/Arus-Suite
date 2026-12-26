import tempfile,time,unittest
from arus.server import Workbench
from arus.core import Case,find_solver

class AlignedRefine(unittest.TestCase):
    def test_plate_exchanger_refine_preserves_topology(self):
        with tempfile.TemporaryDirectory() as temp:
            w=Workbench(temp,find_solver())
            w.change_project({"action":"new","name":"plate","template":"plate-exchanger"})
            before=Case(w.project.case).doc.unwrap()
            with self.assertRaises(ValueError):
                w.edit({"action":"mesh_config","refine_only":True,"refine":2,"budget":50000})
            w.edit({"action":"mesh_config","refine_only":True,"refine":1,"budget":50000})
            after=Case(w.project.case).doc.unwrap()
            after["mesh"]["generate"].pop("refine")
            self.assertEqual(before,after)
            w.start("mesh",2)
            for _ in range(300):
                if w.phase!="running":break
                time.sleep(.1)
            self.assertEqual(w.phase,"done",list(w.logs)[-10:])
            s=w.snapshot();q=s["quality_report"]["quality"]
            self.assertEqual(q["cells"],44800)
            self.assertEqual(q["negative_volumes"],0)
            self.assertEqual({z["name"] for z in s["mesh_zones"]},{"hot_channel","steel_plate","cold_channel"})
            names={b[0] for b in q["boundaries"]}
            self.assertTrue({"cold_inlet","cold_outlet","plate_left","plate_right"}.issubset(names))
            print("Native plate-exchanger refined 5600 → 44800 cells; zones, BCs and geometry retained.")
if __name__=="__main__":unittest.main()
