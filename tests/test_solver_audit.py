"""Native solution accounting: do not conflate convergence and physical balances."""
import tempfile,time,unittest,math
from arus.server import Workbench
from arus.core import find_solver
def wait(w,phase='done'):
 for _ in range(500):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase==phase,list(w.logs)[-15:]
def build_remediated_case(w):
 # Civilian channel with planar protrusion; the exact 2.0 benchmark.
 w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w)
 c=w.cad_workplanes();top=next(x for x in c['faces'] if x['normal'][2]>.99)
 w.cad_start('feature',dict(operation='face_extrude',face_id=top['id'],face_hash=c['face_hash'],mode='join',profile=dict(shape='extrude',points=[[-10,-15],[10,-15],[10,15],[-10,15]],height=20)));wait(w)
 assign={str(f['id']):'inlet' if abs(f['center_mm'][0])<1e-6 else 'outlet' if abs(f['center_mm'][0]-100)<1e-6 else 'wall' for f in w.cad_meta()['faces']}
 w.cad_start('mesh',dict(mesh_size=12,max_cells=50000,fluid_confirmed=True,assignments=assign));wait(w)
 w.edit({'action':'configure_mesh','density':1.2,'viscosity':1.8e-5,'boundaries':{'inlet':{'type':'velocity-inlet','value':.05},'outlet':{'type':'static-pressure-outlet','value':0},'wall':{'type':'wall','value':0}}})
 w.start('flow',2);wait(w)
class SolverAudit(unittest.TestCase):
 def test_actual_remediation_and_mass(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());build_remediated_case(w)
   s=w.result['solves'][-1];digest=w.case_digest()
   audit=w.solution_audit()
   self.assertEqual(audit['native_status'],w.result['status'])
   brief=w.snapshot()['solution_audit'];self.assertEqual(brief['mass'],audit['mass']);self.assertEqual(brief['ledger'],[]);self.assertEqual(brief['boundaries'],[])
   self.assertTrue(audit['converged']);self.assertTrue(audit['remediation']['reported'])
   for k in ('skewed_faces','poor_cells','max_skewness','skewness_limit','changes'):self.assertEqual(audit['remediation'][k],s['remediation'][k])
   self.assertGreater(audit['remediation']['skewed_faces'],0)
   self.assertEqual(audit['mass']['relative'],s['balance']['last']['mass']['relative'])
   self.assertEqual(audit['mass']['imbalance_kg_s'],s['balance']['last']['mass']['imbalance'])
   self.assertNotEqual(audit['mass']['relative'],audit['mass']['imbalance_kg_s'])
   self.assertAlmostEqual(sum(b['mass_flow_kg_s'] for b in audit['boundaries']),audit['mass']['outflow_kg_s'],places=12)
   self.assertEqual(audit['ledger'][0]['quantity'],s['balance']['last']['ledger'][0]['quantity'])
   self.assertEqual(audit['ledger'][0]['unit'],s['balance']['last']['ledger'][0]['unit'])
   self.assertEqual(w.case_digest(),digest)
   self.assertIn(b'Native solver audit',w.report());self.assertIn(b'least-squares',w.report())
   self.assertEqual(Workbench(td,find_solver()).solution_audit(),audit)
   print('native audit actual',audit['mass'],audit['remediation'],flush=True)
   w.edit({'action':'solve','iterations':1,'tolerance':1e-12})
   self.assertIsNone(w.solution_audit())
 def test_failed_and_missing_records_not_invented(self):
  from arus.solver_audit import solve_audit
  synthetic=solve_audit({'converged':False,'mass_imbalance':.1})
  self.assertIsNone(synthetic['mass']['relative']);self.assertIsNone(synthetic['mass']['imbalance_kg_s']);self.assertFalse(synthetic['remediation']['reported']);self.assertEqual(synthetic['ledger'],[])
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());w.edit({'action':'solve','iterations':1,'tolerance':1e-12});w.start('flow',2);wait(w,'diagnostic')
   a=w.solution_audit();self.assertFalse(a['converged']);self.assertEqual(a['native_exit_code'],2);self.assertEqual(a['native_status'],'failed-checks')
   self.assertIn(b'DIAGNOSTIC ONLY',w.report())
 def test_actual_transient_and_species_ledgers(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());w.change_project({'action':'new','name':'Native transient audit','template':'heated-channel'})
   w.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.05,'steps':8,'fields_every':2});w.start('flow',2);wait(w)
   s=w.result['solves'][-1];a=w.solution_audit();m=s['balance']['last']['mass']
   for key,native in [('relative','relative'),('storage_kg_s','storage'),('outflow_kg_s','outflow'),('imbalance_kg_s','imbalance')]:self.assertEqual(a['mass'][key],m[native])
   self.assertEqual(a['balance_iteration'],s['balance']['last'].get('iteration'))
   w.change_project({'action':'new','name':'Native species audit','template':'species-channel'});w.start('flow',2);wait(w)
   s=w.result['solves'][-1];a=w.solution_audit()
   raw=next(q for q in s['balance']['last']['ledger'] if q['quantity']=='species CO2')
   row=next(q for q in a['ledger'] if q['quantity']=='species CO2')
   self.assertEqual(row['unit'],raw['unit']);self.assertEqual(row['relative'],raw['relative'])
   self.assertEqual(row['imbalance'],raw['imbalance']);self.assertEqual([t['value'] for t in row['terms']],[t['value'] for t in raw['terms']])
