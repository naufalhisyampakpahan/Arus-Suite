import copy,json, tempfile, time, unittest
from arus.core import Case, find_solver
from arus.server import Workbench
from arus.heat_exchanger import summarize
class PlateExchangerTests(unittest.TestCase):
 def wait(self,w):
  for _ in range(1800):
   if w.phase!="running":break
   time.sleep(.1)
  self.assertEqual(w.phase,"done",list(w.logs)[-20:])
 def test_counterflow_actual_ports_and_thermal_balance(self):
  with tempfile.TemporaryDirectory() as path:
   w=Workbench(path,find_solver())
   w.change_project({"action":"new","name":"Plate and frame demo","template":"plate-exchanger"})
   w.start("mesh",2);self.wait(w)
   self.assertEqual({z["name"]:z["cells"] for z in w.zone_catalog()},{"hot_channel":2400,"steel_plate":800,"cold_channel":2400})
   w.start("flow",2);self.wait(w)
   snap=w.snapshot();h=snap["exchanger_summary"]
   self.assertTrue(h["converged"])
   for k in ("hot_mass_imbalance_fraction","cold_mass_imbalance_fraction","imbalance_fraction"):self.assertLess(h[k],.001)
   self.assertAlmostEqual(h["hot_in"]["temperature_k"],340,places=4)
   self.assertAlmostEqual(h["cold_in"]["temperature_k"],300,places=4)
   self.assertTrue(300<h["cold_out"]["temperature_k"]<h["hot_out"]["temperature_k"]<340)
   self.assertTrue(90<h["duty_w"]<105)
   self.assertTrue(3<h["hot_dp_pa"]<5)
   self.assertTrue(3<h["cold_dp_pa"]<5)
   self.assertTrue(.2<h["effectiveness"]<.35)
   self.assertIn("temperature",snap["mesh"]["fields"])
   self.assertTrue(w.view({"field":"temperature","mode":"slice"})["positions"])
   self.assertIn(b"Plate &amp; frame counterflow performance",w.report())
   # Convergence alone does not suffice: missing cold ports must invalidate performance.
   broken=copy.deepcopy(w.result)
   broken["solves"][-1]["boundaries"]=[b for b in broken["solves"][-1]["boundaries"] if b["name"]!="cold_inlet"]
   self.assertIsNone(summarize(Case(w.project.case).doc.unwrap(),broken))
   print("PLATE EXCHANGER",json.dumps(h),flush=True)
if __name__=="__main__":unittest.main(verbosity=2)
