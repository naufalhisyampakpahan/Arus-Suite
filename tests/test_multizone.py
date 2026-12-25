import base64,json,math,tempfile,time,unittest
from pathlib import Path
from arus.core import ROOT,Case,find_solver
from arus.server import Workbench

def wait(w):
 for _ in range(1200):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-20:]

class MultizoneTests(unittest.TestCase):
 def test_multizone_step_to_cht_roundtrip(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest("Optional CAD unavailable")
   f=ROOT/'examples'/'cht-two-layer.step';d=dict(action='import_multizone',files=[dict(name=f.name,data=base64.b64encode(f.read_bytes()).decode())],size_mm=6,budget=100000,algorithm='hxt')
   w.change_project(d);meta=w.multizone_meta();self.assertTrue(meta['native_verified']);self.assertEqual(len(meta['zones']),2);self.assertEqual(len(meta['interfaces']),1)
   self.assertAlmostEqual(meta['volume_m3'],.00006,places=10);self.assertAlmostEqual(meta['native_volume_m3'],.00006,places=10)
   w.start('mesh',2);wait(w);self.assertEqual(len(w.zone_catalog()),2);self.assertEqual(len(w.quality_report['quality']['boundaries']),10)
   self.assertNotIn('fluid',Case(w.project.case).doc.unwrap())
   rows={b[0]:dict(type='wall',value=0) for b in w.quality_report['quality']['boundaries']}
   w.edit(dict(action='configure_mesh',density=998.2,viscosity=.001,boundaries=rows))
   w.edit(dict(action='material',mode='custom',temperature=300,pressure=101325,density=998.2,viscosity=.001,specific_heat=4180,conductivity=.6))
   w.edit(dict(action='energy',enabled=True,initial=300,temperature_dependent=False))
   for b in meta['boundaries']:
    y=b['centre_m'][1]
    if abs(y)<1e-6 or abs(y-.06)<1e-6:w.edit(dict(action='thermal_boundary',boundary=b['name'],mode='temperature',value=330 if abs(y)<1e-6 else 300))
   w.edit(dict(action='cht_set',zones=['zone_1'],density=2700,specific_heat=900,conductivity=15,initial=300,resistance=0,energy_tolerance=1e-9,energy_iterations=300,energy_sweeps=2))
   w.edit(dict(action='numerics',algorithm='simplec',tolerance=1e-9,iterations=3000,scheme='upwind',momentum_relaxation=.75,pressure_relaxation=.3,turbulence='laminar'))
   w.start('flow',2);wait(w);s=w.result['solves'][0];self.assertTrue(s['converged'])
   q=next(b for row in s['scalars'] for b in row['boundaries'] if b.get('interface'))
   exact=30*.001/(.02/15+.04/.6)
   self.assertLess(abs(q['heat_flow']/exact-1),.01)
   self.assertLess(abs(s['balance']['first_law'][0]['relative']),.005)
   print('MULTIZONE STEP',meta['cells'],meta['native_volume_m3'],q['heat_flow'],exact,s['balance']['first_law'][0]['relative'],flush=True)
   from arus.bundle import export_bundle
   b=export_bundle(w.project.case);w.change_project(dict(action='import',files=[dict(name='multi.zip',data=base64.b64encode(b).decode())]))
   self.assertTrue(w.multizone_meta()['native_verified']);w.start('mesh',2);wait(w);self.assertEqual(len(w.zone_catalog()),2)
 def test_reject_overlapping_and_disconnected(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   if not w.cad_status:self.skipTest("Optional CAD unavailable")
   import cadquery as cq
   a=cq.Workplane('XY').box(20,20,20,centered=(False,False,False)).val()
   for offset in (10,30):
    f=Path(t)/f'bad{offset}.step';cq.exporters.export(cq.Compound.makeCompound([a,a.translate((offset,0,0))]),str(f))
    old=w.project.folder
    with self.assertRaises(ValueError):w.change_project(dict(action='import_multizone',files=[dict(name=f.name,data=base64.b64encode(f.read_bytes()).decode())],size_mm=5,budget=100000,algorithm='hxt'))
    self.assertEqual(w.project.folder,old)
if __name__=='__main__':unittest.main(verbosity=2)
