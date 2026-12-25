import base64,tempfile,unittest,time
from pathlib import Path
from arus.core import Case,find_solver
from arus.server import Workbench

def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]

def settings(zones=["plate"],r=0):
 return dict(action="cht_set",zones=zones,density=2700,specific_heat=900,conductivity=15,initial=300,resistance=r)

class CHTTests(unittest.TestCase):
 def test_analytic_and_contact_resistance(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({"action":"new","name":"Conduction","template":"cht-conduction"})
   rev=w.project.case
   with self.assertRaises(ValueError):w.edit(settings())
   self.assertEqual(rev,w.project.case)
   w.start('mesh',2);wait(w);self.assertEqual({z['name']:z['cells'] for z in w.zone_catalog()},{'fluid':200,'plate':100})
   for resistance in [0,.01]:
    w.edit(settings(r=resistance))
    for d in [{'action':'energy','enabled':False},{'action':'vof_set'}]:
     with self.assertRaises(ValueError):w.edit(d)
    w.start('flow',2);wait(w);s=w.result["solves"][0]
    self.assertTrue(s["converged"])
    q=next(b for b in s["scalars"][0]["boundaries"] if b.get("interface"))
    exact=30*.1*.01/(.02/15+.04/.6+resistance)
    self.assertLess(abs(q["heat_flow"]/exact-1),.002)
    self.assertLess(max(abs(b['relative']) for b in s['balance']['first_law']),.001)
    self.assertIn('zone',w.snapshot()['mesh']['fields']);self.assertIn('temperature',w.snapshot()['mesh']['fields'])
    self.assertTrue(w.view({'field':'zone','mode':'slice'})['positions'])
    self.assertIn(b'Native conjugate heat transfer interfaces',w.report())
    print('CHT CONDUCTION',resistance,exact,q["heat_flow"],s["balance"]["first_law"][0]["relative"],flush=True)
 def test_forced_channel_and_imported_mesh(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({"action":"new","name":"Heated channel","template":"cht-channel"})
   w.start("mesh",2);wait(w)
   mesh=w.grid_path.read_bytes()
   w.start("flow",2);wait(w);s=w.result["solves"][0];self.assertTrue(s["converged"])
   bs=s["scalars"][0]["boundaries"];q=next(b for b in bs if b.get("interface"));out=next(b for b in bs if b["boundary"]=="fluid_out")
   self.assertGreater(q["heat_flow"],4);self.assertGreater(out["mixed_mean"],300.5);self.assertLess(out["mixed_mean"],302)
   self.assertLess(max(abs(b['relative']) for b in s['balance']['first_law']),.001)
   print("CHT CHANNEL",q["heat_flow"],out["mixed_mean"],flush=True)
   # Round trip through the actual user import path; mesh zones must not be lost.
   w.change_project({"action":"import","files":[{"name":"multizone.vtkhdf","data":base64.b64encode(mesh).decode()}]})
   w.start("mesh",2);wait(w)
   self.assertEqual({z['name']:z['cells'] for z in w.zone_catalog()},{'fluid':200,'plate':100})
   names=[b[0] for b in w.quality_report["quality"]["boundaries"]]
   rows={n:{"type":"wall","value":0} for n in names};rows["fluid_in"]={"type":"velocity-inlet","value":.003};rows["fluid_out"]={"type":"static-pressure-outlet","value":0}
   for n in ("zmin","zmax"):rows[n]={"type":"symmetry","value":0}
   w.edit({"action":"configure_mesh","density":998.2,"viscosity":.001,"boundaries":rows})
   w.edit({"action":"material","mode":"custom","temperature":300,"pressure":101325,"density":998.2,"viscosity":.001,"specific_heat":4180,"conductivity":.6})
   w.edit({"action":"energy","enabled":True,"initial":300,"temperature_dependent":False})
   w.edit({"action":"thermal_boundary","boundary":"ymin","mode":"temperature","value":330})
   w.edit({"action":"thermal_boundary","boundary":"fluid_in","mode":"temperature","value":300})
   w.edit(settings());w.start("flow",2);wait(w);ss=w.result["solves"][0]
   self.assertTrue(ss["converged"]);rr=next(b for b in ss["scalars"][0]["boundaries"] if b.get("interface"))
   self.assertLess(abs(rr["heat_flow"]/q["heat_flow"]-1),.01)
   print("CHT IMPORT",rr["heat_flow"],flush=True)
 def test_new_aligned_zone_guard(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());c=Case(w.project.case).doc.unwrap();dy=c["mesh"]["generate"]["upper"][1]/c["mesh"]["generate"]["cells"][1]
   with self.assertRaises(ValueError):w.edit(dict(action="cht_zone",name="plate",axis="y",side="lower",cut=dy*.5))
   w.edit(dict(action="cht_zone",name="plate",axis="y",side="lower",cut=dy))
   with self.assertRaises(ValueError):w.edit(dict(action="cht_zone",name="plate2",axis="y",side="lower",cut=dy*2))
   w.start("mesh",2);wait(w);self.assertEqual({z['name']:z['cells'] for z in w.zone_catalog()},{'fluid':1344,'plate':192})
   with self.assertRaises(ValueError):w.edit(settings())
if __name__=="__main__":unittest.main(verbosity=2)
