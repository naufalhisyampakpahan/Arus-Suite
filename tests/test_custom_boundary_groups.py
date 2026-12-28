"""Native independent CAD physical groups and separate boundary conditions."""
import tempfile,unittest,math,time
from arus.server import Workbench
from arus.core import find_solver
from arus.boundary_groups import role,validate
from tests.test_rigid_transform import wait
def mapped_box(w):
 w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w);w.cad_start('feature',{'operation':'translate','offset_mm':[20,0,0]});wait(w);m=w.cad_meta()
 assign={}
 for f in m['faces']:
  x,y,z=f['center_mm'];name='inlet_feed' if abs(x-20)<1e-6 else 'outlet_product' if abs(x-120)<1e-6 else 'inlet_recycle' if abs(y)<1e-6 else 'wall_hot' if abs(z-50)<1e-6 else 'wall_other';assign[str(f['id'])]=name
 return assign
class CustomBoundaryGroups(unittest.TestCase):
 def test_actual_distinct_native_groups_and_mass_flux(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());assign=mapped_box(w);old=w.cad_ref
   for invalid in [{'assignments':{**assign,next(iter(assign)):'inlet Feed'},'fluid_confirmed':True},{'assignments':{i:'wall_hot' for i in assign},'fluid_confirmed':True},{'assignments':assign,'fluid_confirmed':False}]:
    with self.assertRaises(ValueError):w.save_face_map(invalid)
   w.save_face_map({'assignments':assign,'fluid_confirmed':True});self.assertEqual(w.cad_meta()['draft_assignments'],assign)
   with self.assertRaises(ValueError):w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'local_group':'inlet_unknown','fluid_confirmed':True,'assignments':assign})
   w.cad_start('mesh',{'mesh_size':8,'max_cells':100000,'local_group':'inlet_feed','local_ratio':.7,'local_distance_mm':10,'fluid_confirmed':True,'assignments':assign});wait(w)
   m=w.cad_meta();self.assertEqual(set(m['boundaries']),set(assign.values()));self.assertEqual(m['mesh_controls']['local_group'],'inlet_feed');self.assertEqual(m['boundary_roles']['inlet_recycle'],'inlet')
   native_names={x[0] for x in w.quality_report['quality']['boundaries']};self.assertEqual(native_names,set(assign.values()))
   rows={g:{'type':'velocity-inlet','value':.05 if g=='inlet_feed' else .025} if role(g)=='inlet' else {'type':'static-pressure-outlet','value':0} if role(g)=='outlet' else {'type':'wall','value':0} for g in native_names}
   w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':rows});w.start('flow',2);wait(w)
   b={x['name']:x for x in w.result['solves'][-1]['boundaries']};self.assertAlmostEqual(b['inlet_feed']['mass_flow'],-.00024,places=9);self.assertAlmostEqual(b['inlet_recycle']['mass_flow'],-.00015,places=9);self.assertAlmostEqual(b['outlet_product']['mass_flow'],.00039,places=8);self.assertIn('wall_hot',b);self.assertIn('wall_other',b)
   # Remeshing with identical named groups preserves existing physics.
   w.cad_start('mesh',{'mesh_size':10,'max_cells':100000,'fluid_confirmed':True,'assignments':assign});wait(w)
   self.assertEqual(w.snapshot()['case']['boundary']['inlet_feed']['normal_velocity'],.05);self.assertEqual(w.snapshot()['case']['boundary']['inlet_recycle']['normal_velocity'],.025)
   print('NATIVE CUSTOM BOUNDARIES',[(k,b[k]['mass_flow']) for k in sorted(b)],'preserved independent BCs',flush=True)
 def test_names_and_role_limits(self):
  self.assertEqual(role('inlet_feed_2'),'inlet');self.assertEqual(role('symmetry_axis'),'symmetry')
  for name in ['inlet_','Wall_hot','inlet_feed__x','../../inlet','inlet_1','wall_'+('x'*30),'fluid','outlet hot',True]:
   self.assertIsNone(role(name))
  with self.assertRaises(ValueError):validate({'1':'inlet_a','2':'inlet_b'},[1,2],True)
