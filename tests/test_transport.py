import tempfile,time,unittest
from arus.core import Case,find_solver
from arus.server import Workbench
def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class TransportTests(unittest.TestCase):
 def test_tracer_definition_boundaries_and_solve(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver())
   w.edit({'action':'scalar_set','name':'tracer','diffusivity':.001,'initial':0,'source':0,'bounded':True,'minimum':0,'maximum':1,'turbulent_schmidt':.85})
   c=Case(w.project.case).doc.unwrap();self.assertEqual(c['boundary']['xmin']['scalar']['tracer']['value'],0)
   for b,v in [('xmin',1),('ymin',0),('ymax',0)]:w.edit({'action':'scalar_boundary','name':'tracer','boundary':b,'mode':'value','value':v})
   with self.assertRaises(ValueError):w.edit({'action':'scalar_boundary','name':'tracer','boundary':'xmin','mode':'value','value':1.1})
   with self.assertRaises(ValueError):w.edit({'action':'scalar_boundary','name':'tracer','boundary':'xmax','mode':'value','value':.5})
   w.start('flow',2);wait(w);s=w.result['solves'][0];self.assertTrue(s['converged']);r=s['scalars'][0];self.assertEqual(r['name'],'tracer')
   self.assertTrue(.05<r['min']<.2 and .99<r['max']<1.01)
   self.assertIn('tracer',w.snapshot()['mesh']['fields'])
   self.assertTrue(w.view({'field':'tracer','mode':'slice'})['positions']);self.assertTrue(any('scalar_tracer' in x for x in w.snapshot()['residuals']))
   self.assertIn(b'Native scalar / species transport',w.report())
   print('TRACER',s['iterations'],r['min'],r['max'],r['boundaries'][1]['mixed_mean'],flush=True)
   w.edit({'action':'scalar_remove','name':'tracer'});self.assertNotIn('scalars',Case(w.project.case).doc.unwrap())
 def test_species_nonreacting_and_reject_nonclosure(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());v={'action':'species_set','names':['N2','CO2'],'closure':'N2','initial':{'N2':1,'CO2':0},'schmidt':.7,'turbulent_schmidt':.7,'inlets':{'xmin':{'fractions':{'N2':.8,'CO2':.2},'convective_only':False}}}
   with self.assertRaises(ValueError):w.edit(dict(v,initial={'N2':.9,'CO2':0}))
   w.edit(v);c=Case(w.project.case).doc.unwrap();self.assertEqual(c['species']['closure'],'N2')
   w.edit({'action':'boundary_type','boundary':'xmin','type':'velocity-inlet','velocity_mode':'normal','value':.1})
   self.assertEqual(Case(w.project.case).doc.unwrap()['boundary']['xmin']['species']['mass_fractions']['CO2'],.2)
   w.start('flow',2);wait(w);s=w.result['solves'][0];self.assertTrue(s['converged'])
   a=w.grid.GetCellData().GetArray('Y_CO2');self.assertIsNotNone(a);lo,hi=a.GetRange();self.assertAlmostEqual(lo,.2,places=5);self.assertAlmostEqual(hi,.2,places=5)
   self.assertIn('Y_CO2',w.snapshot()['mesh']['fields'])
   print('SPECIES',s['iterations'],lo,hi,flush=True)
   w.edit({'action':'species_remove'});self.assertNotIn('species',Case(w.project.case).doc.unwrap())
 def test_two_stream_species_mixing(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Two streams','template':'species-channel'});w.start('flow',2);wait(w)
   s=w.result['solves'][0];self.assertTrue(s['converged']);q=next(q for q in s['scalars'] if q['name']=='Y_CO2');out=next(b for b in q['boundaries'] if b['boundary']=='xmax')
   expected=.018*.2/(.03+.018);self.assertLess(abs(out['mixed_mean']-expected),1e-4);self.assertTrue(0<=q['min']<q['max']<=1)
   led=next(v for v in s['balance']['last']['ledger'] if v['quantity']=='species CO2')
   self.assertLess(abs(led['relative']),.001)
   print('MIXING',expected,out['mixed_mean'],q['min'],q['max'],led['relative'],flush=True)
 def test_buoyancy_natural_convection(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Buoyant cavity','template':'buoyant-cavity'})
   w.edit({'action':'buoyancy','mode':'none'});w.start('flow',2);wait(w)
   zero=w.grid.GetCellData().GetArray('speed').GetRange()[1];self.assertLess(zero,1e-7)
   w.edit({'action':'buoyancy','mode':'boussinesq','vector':[0,-9.81,0],'reference_temperature':300,'expansion_coefficient':.0033333333333})
   with self.assertRaises(ValueError):w.edit({'action':'energy','enabled':False})
   w.start('flow',2);wait(w);s=w.result['solves'][0];self.assertTrue(s['converged'])
   vmax=w.grid.GetCellData().GetArray('speed').GetRange()[1];self.assertTrue(.005<vmax<.03);self.assertIn('static_pressure',w.snapshot()['mesh']['fields'])
   self.assertLess(abs(s['balance']['first_law'][0]['relative']),.001)
   print('BUOYANCY',s['iterations'],zero,vmax,s['balance']['first_law'][0]['relative'],flush=True)
if __name__=='__main__':unittest.main(verbosity=2)
