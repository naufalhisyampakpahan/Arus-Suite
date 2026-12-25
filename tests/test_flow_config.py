import math,tempfile,time,unittest
from arus.server import Workbench
from arus.core import find_solver,Case,Solver
from arus.flow_config import catalogue,material_at
def wait(w):
 for _ in range(500):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-10:]
class FlowConfig(unittest.TestCase):
 def test_native_catalogue(self):
  exe=find_solver();c=catalogue(exe);self.assertIn('mass-flow-inlet',c['boundary_types']);self.assertIn('piso',c['algorithms'])
  a=material_at(exe,'air',300,101325);self.assertAlmostEqual(a['density']['value'],1.1766,places=3)
  with self.assertRaises(ValueError):material_at(exe,'air',1200,101325)
  self.assertGreater(material_at(exe,'water',300,101325)['density']['value'],990)
 def test_energy_and_transient(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.edit({'action':'dimensions','lengths':[.2,.04,.04],'cells':[24,8,8]})
   w.edit({'action':'material','mode':'database','material':'air','temperature':300,'pressure':101325})
   f=Case(w.project.case).value('fluid');self.assertNotIn('density',f)
   w.edit({'action':'boundary_type','boundary':'xmin','type':'mass-flow-inlet','value':9.4e-6})
   w.edit({'action':'energy','enabled':True,'initial':300,'source':0,'temperature_dependent':False})
   w.edit({'action':'thermal_boundary','boundary':'xmin','mode':'temperature','value':300})
   w.edit({'action':'thermal_boundary','boundary':'ymax','mode':'temperature','value':330})
   w.edit({'action':'numerics','algorithm':'simplec','scheme':'upwind','turbulence':'laminar','tolerance':1e-5,'iterations':1500,'momentum_relaxation':.7,'pressure_relaxation':.3})
   w.start('flow',2);wait(w);sol=w.result['solves'][-1];self.assertTrue(sol['converged'])
   lo,hi=w.grid.GetCellData().GetArray('temperature').GetRange();self.assertTrue(300<=lo<310 and 320<hi<330);self.assertLess(abs(sol['balance']['first_law'][0]['relative']),.01)
   print('FIXED TEMPERATURE',sol['iterations'],lo,hi,flush=True)
   w.edit({'action':'thermal_boundary','boundary':'ymax','mode':'heat_flux','value':5})
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);self.assertGreater(w.grid.GetCellData().GetArray('temperature').GetRange()[1],301)
   w.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.05,'steps':5})
   self.assertEqual(Case(w.project.case).value('solver','algorithm'),'piso')
   w.start('flow',2);wait(w);tr=w.result['solves'][-1]['transient'];self.assertEqual(tr['last_step'],5);self.assertAlmostEqual(tr['time'],.25)
   w.edit({'action':'time','transient':False});self.assertEqual(Case(w.project.case).value('solver','algorithm'),'simplec')
   w.edit({'action':'energy','enabled':False});self.assertIsNone(Case(w.project.case).value('energy'));self.assertIsNone(Case(w.project.case).value('boundary','xmin','energy'))
 def test_all_boundary_checks_and_revision_names(self):
  types=[('wall','ymax',{'velocity':[0,0,0]}),('slip-wall','ymax',{}),('symmetry','ymax',{}),('velocity-inlet','xmin',{'velocity_mode':'vector','velocity':[.1,0,0]}),('mass-flow-inlet','xmin',{'value':.03}),('static-pressure-inlet','xmin',{'value':1}),('total-pressure-inlet','xmin',{'value':1}),('static-pressure-outlet','xmax',{'value':0}),('total-pressure-outlet','xmax',{'value':0})]
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());names=set()
   for typ,b,args in types:
    w.edit({'action':'boundary_type','boundary':b,'type':typ,**args})
    result=Solver(find_solver()).execute('check',w.project.case)
    self.assertEqual(result.returncode,0,result.stderr);names.add(w.project.case.name)
   self.assertEqual(len(names),len(types));self.assertTrue(all(len(n)<65 for n in names))
   with self.assertRaises(ValueError):w.edit({'action':'boundary_type','boundary':'xmax','type':'convective-outlet'})
   w.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.02,'steps':5})
   w.edit({'action':'boundary_type','boundary':'xmin','type':'velocity-inlet','velocity_mode':'normal','value':.1})
   w.edit({'action':'boundary_type','boundary':'xmax','type':'convective-outlet'})
   self.assertEqual(Solver(find_solver()).execute('check',w.project.case).returncode,0)
   with self.assertRaises(ValueError):w.edit({'action':'time','transient':False})
 def test_turbulence_and_invalid_data(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.edit({'action':'dimensions','lengths':[.2,.04,.04],'cells':[24,8,8]})
   with self.assertRaises(ValueError):w.edit({'action':'material','mode':'custom','density':-1,'viscosity':.001})
   w.edit({'action':'material','mode':'database','material':'air','temperature':300,'pressure':101325})
   w.edit({'action':'boundary_type','boundary':'xmin','type':'velocity-inlet','velocity_mode':'normal','value':5,'intensity':.05,'length_scale':.003})
   w.edit({'action':'numerics','algorithm':'simplec','scheme':'upwind','turbulence':'k-omega-sst','tolerance':.0001,'iterations':1000,'momentum_relaxation':.6,'pressure_relaxation':.3})
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged']);self.assertIn('omega',w.snapshot()['mesh']['fields'])
   print('SST',w.result['solves'][-1]['iterations'],'limitations retained',len(w.result.get('limitations',[])))
if __name__=='__main__':unittest.main(verbosity=2)
