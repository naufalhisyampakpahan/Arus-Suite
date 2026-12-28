import unittest,tempfile,time,math
from arus.server import Workbench
from arus.core import find_solver
from arus.sketch_offset import offset_polygon,preview
from arus.polygon_holes import area
def wait(w):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-10:]
def draft(points,mode='polygon',**kw):
 return {'mode':mode,'points':points,'closed':True,'height':100,'plane':'XY','offset':0,'holes':[],'polygon_holes':[],**kw}
class OffsetSketch(unittest.TestCase):
 def test_exact_polygon_circle_guards(self):
  rect=[[0,0],[80,0],[80,60],[0,60]]
  self.assertAlmostEqual(area(offset_polygon(rect,-5)),3500);self.assertAlmostEqual(area(offset_polygon(rect,5)),6300)
  self.assertAlmostEqual(area(offset_polygon(rect[::-1],-5)),3500)
  conc=[[0,0],[80,0],[80,30],[40,30],[40,60],[0,60]]
  self.assertEqual(area(offset_polygon(conc,-5)),2300)
  self.assertEqual(area(offset_polygon(conc,5)),5100)
  for p,d in [(rect,-30),(conc,-25),([[0,0],[80,0],[80,60],[0,60],[0,30]],5)]:
   with self.assertRaises(ValueError):offset_polygon(p,d)
  circle=draft([],mode='circle',center=[20,20],radius=30);r=preview(circle,-5,'inner_loop')
  self.assertAlmostEqual(r['net_area_mm2'],math.pi*(30**2-25**2));self.assertEqual(r['candidate_profile']['holes'][0]['radius'],25)
  for d,dist,mode in [(circle,2,'inner_loop'),(circle,-29,'replace'),(draft(rect,constraints=[{'kind':'horizontal','edge':0}]),5,'replace'),(draft(rect,corner_features=[{'vertex':0,'kind':'fillet','size_mm':5}]),5,'replace'),(draft(rect,holes=[{'x':6,'y':6,'radius':5}]),-5,'replace')]:
   with self.assertRaises(ValueError):preview(d,dist,mode)
 def test_native_preview_then_CAD_and_flow(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());p=draft([[0,0],[80,0],[80,30],[40,30],[40,60],[0,60]],constraints=[{'kind':'horizontal','edge':0}])
   w.save_sketch(p);old=w.sketch_draft();rev=w.revision()
   r=w.sketch_offset({'draft':p,'distance_mm':-5,'mode':'inner_loop'});self.assertEqual(r['net_area_mm2'],1300);self.assertEqual(old,w.sketch_draft());self.assertEqual(rev,w.revision())
   w.cad_start('build',r['candidate_profile']);wait(w);m=w.cad_meta();self.assertAlmostEqual(m['volume_m3'],.00013,places=12)
   # ordinary generated extrusion has native cap assignment plus imported inner loops; verify actual mesh/flow
   if m.get('meshable'):
    assigns={str(f['id']):'inlet' if abs(f['center_mm'][2])<1e-6 else 'outlet' if abs(f['center_mm'][2]-100)<1e-6 else 'wall' for f in m['faces']}
    w.cad_start('mesh',{'mesh_size':5,'max_cells':100000,'fluid_confirmed':True,'assignments':assigns});wait(w);w.edit({'action':'configure_mesh','density':1.2,'viscosity':.001,'boundaries':{'inlet':{'type':'velocity-inlet','value':.06},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}})
   else:w.cad_start('mesh',{'mesh_size':5,'max_cells':100000});wait(w)
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   print('OFFSET SOLVE',r['net_area_mm2'],m['volume_m3'],w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],flush=True)
