import tempfile,time,unittest
from arus.core import Case,find_solver
from arus.server import Workbench

def wait(w):
 for _ in range(600):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]

def cfg():
 return dict(action='vof_set',phases=[dict(name='water',density=998.2,viscosity=.001),dict(name='air',density=1.2,viscosity=.000018)],gravity=[0,-9.81,0],surface_tension=0,scheme='thinc',max_courant=.25,initial=0,regions=[dict(shape='box',lower=[0,0,0],upper=[.1,.15,.01],alpha=1)],inflow={})

class MultiphaseTests(unittest.TestCase):
 def test_closed_dam_break_native(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'VOF','template':'vof-dam-break'})
   revision=w.project.case
   for d in [dict(cfg(),initial=1.01),dict(cfg(),max_courant=1.1),dict(cfg(),regions=[dict(shape='box',lower=[0,0,0],upper=[0,0,0],alpha=1)])]:
    with self.assertRaises(ValueError):w.edit(d)
    self.assertEqual(revision,w.project.case)
   w.edit(cfg());self.assertEqual(Case(w.project.case).doc.unwrap()['vof']['phase'][0]['name'],'water')
   for d in [{'action':'time','transient':False},{'action':'energy','enabled':True},{'action':'buoyancy','mode':'none'},{'action':'boundary_type','boundary':'xmin','type':'velocity-inlet','value':.1}]:
    with self.assertRaises(ValueError):w.edit(d)
   w.start('flow',2);wait(w);m=w.snapshot();s=m['summary']['solves'][0]
   self.assertEqual(s['transient']['last_step'],60);self.assertTrue(s['converged'])
   self.assertEqual(len(m['timeline']),6);self.assertIn('volume_fraction',m['mesh']['fields'])
   a,z=m['vof_summary']['first'],m['vof_summary']['last']
   expected=.1*.15*.01
   self.assertLess(abs(z['volume']/expected-1),1e-6);self.assertGreater(z['x_max']-a['x_max'],.05)
   self.assertGreaterEqual(z['alpha_min'],-1e-10);self.assertLessEqual(z['alpha_max'],1+1e-10)
   self.assertEqual(z['volume_out'],0)
   for i in (0,5):
    view=w.view({'field':'volume_fraction','mode':'slice','frame':i});self.assertEqual(view['range'],[0.,1.]);self.assertTrue(view['positions'])
   self.assertIn(b'Native VOF diagnostics',w.report())
   print('VOF DAM BREAK',a['volume'],z['volume'],a['x_max'],z['x_max'],z['alpha_min'],z['alpha_max'],len(m['timeline']),flush=True)
   w.edit({'action':'vof_remove'});c=Case(w.project.case).doc.unwrap();self.assertNotIn('vof',c);self.assertIn('time',c);self.assertIn('gravity',c)
 def test_open_channel_new_case_and_advanced_guard(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());d=dict(cfg(),regions=[],gravity=[0,0,0],inflow={'xmin':.4},initial=.4,scheme='upwind')
   with self.assertRaises(ValueError):w.edit(d)
   w.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.01,'steps':5,'fields_every':1})
   with self.assertRaises(ValueError):w.edit(dict(d,inflow={}))
   w.edit(d)
   w.start('flow',2);wait(w);m=w.snapshot();a=m['vof_summary']['last']
   self.assertAlmostEqual(a['alpha_min'],.4,places=6);self.assertAlmostEqual(a['alpha_max'],.4,places=6)
   self.assertAlmostEqual(a['volume'],.2,places=6)
   print('VOF OPEN',a['alpha_min'],a['alpha_max'],a['volume'],flush=True)
   c=Case(w.project.case);c.doc['vof']['thinc_beta']=3.5
   w.edit({'action':'toml','text':__import__('tomlkit').dumps(c.doc)})
   rev=w.project.case
   with self.assertRaises(ValueError):w.edit(d)
   with self.assertRaises(ValueError):w.edit({'action':'vof_remove'})
   self.assertEqual(rev,w.project.case)
if __name__=='__main__':unittest.main(verbosity=2)
