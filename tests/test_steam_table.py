"""Native IAPWS-IF97 contract, published verification points, phase semantics."""
import math,tempfile,unittest
from arus.core import find_solver
from arus.server import Workbench
class SteamTableTests(unittest.TestCase):
 def test_published_reference_and_inverse(self):
  from arus.steam_table import steam_state
  exe=find_solver()
  # IAPWS R7-97(2012), Tables 5, 15, 33 and 42; published reference check.
  refs=[(3e6,300,1.00215168e-3,115331.273,392.294792),
        (80e6,300,.971180894e-3,184142.828,368.563852),
        (3e6,500,1.20241800e-3,975542.239,2580.41912),
        (3500,300,39.4913866,2549911.45,8522.38967),
        (25583701.8,650,.002,1863430.19,4054.27273),
        (500000,1500,1.38455090,5219768.55,9654.08875)]
  for p,t,v,h,s in refs:
   st=steam_state(exe,dict(pressure=p,temperature=t))['native']['state']
   for key,expected in [('specific_volume',v),('enthalpy',h),('entropy',s)]:
    self.assertTrue(math.isclose(st[key],expected,rel_tol=3e-7),(key,st[key],expected))
  st=steam_state(exe,dict(pressure=3e6,temperature=300))['native']['state']
  for k in ('enthalpy','entropy'):
   inv=steam_state(exe,{'pressure':3e6,k:st[k]})['native']['state']
   self.assertAlmostEqual(inv['temperature'],300,places=5)
  self.assertEqual(steam_state(exe,dict(pressure=25e6,temperature=650))['native']['state']['phase'],'supercritical')
 def test_two_phase_sat_and_table(self):
  from arus.steam_table import steam_state,steam_saturation_table
  exe=find_solver()
  sat=steam_state(exe,{'pressure':1e5})['native']['saturation'];self.assertAlmostEqual(sat['temperature'],372.7559186,places=5)
  inverse=steam_state(exe,{'temperature':sat['temperature']})['native']['saturation'];self.assertAlmostEqual(inverse['pressure'],1e5,places=4)
  for x in (0,.4,1):
   for mode in ({'pressure':1e5,'quality':x},{'temperature':sat['temperature'],'quality':x}):
    a=steam_state(exe,mode);s=a['native']['state']
    self.assertEqual(a['quality_kind'],'mass_fraction');self.assertAlmostEqual(s['enthalpy'],sat['liquid']['enthalpy']+x*sat['enthalpy_of_evaporation'],places=4)
    if 0<x<1:
     self.assertEqual(s['phase'],'two-phase');self.assertIsNone(s['specific_heat']);self.assertIsNone(s['viscosity'])
     self.assertEqual(set(s['mixture_viscosity']),{'mcadams','cicchitti','dukler'})
  a=steam_state(exe,{'pressure':1e5,'temperature':sat['temperature']})
  self.assertIn('near_saturation_pt',a['warnings'])
  a=steam_state(exe,{'pressure':1e5,'temperature':300})
  self.assertEqual(a['quality_kind'],'native_indicator');self.assertLess(a['native']['state']['quality'],0)
  table=steam_saturation_table(exe,{'axis':'pressure','start':1e5,'end':1e6,'count':5,'spacing':'log'})
  self.assertEqual(len(table['rows']),5)
  self.assertEqual(table['rows'][0]['pressure'],1e5);self.assertEqual(table['rows'][-1]['pressure'],1e6)
  self.assertTrue(all(x['temperature']<y['temperature'] and x['enthalpy_of_evaporation']>y['enthalpy_of_evaporation'] for x,y in zip(table['rows'],table['rows'][1:])))
  t=steam_saturation_table(exe,{'axis':'temperature','start':300,'end':400,'count':3,'spacing':'linear'})
  self.assertEqual([a['temperature'] for a in t['rows']],[300,350,400])
  print('IF97 1 bar Ts, hfg, quality .4',sat['temperature'],sat['enthalpy_of_evaporation'],flush=True)
 def test_contract_invalid_and_read_only(self):
  from arus.steam_table import steam_state,steam_saturation_table
  exe=find_solver()
  for args in ({},{'pressure':1e5,'temperature':300,'quality':.5},{'pressure':True},{'pressure':-1},{'pressure':1e5,'temperature':float('nan')},{'pressure':1e5,'quality':1.1},{'pressure':25e6},{'temperature':647.096},{'pressure':1e8,'temperature':1800},{'pressure':1e5,'enthalpy':-1000},{'pressure':1e5,'journal':'x'}):
   with self.assertRaises(ValueError,msg=str(args)):steam_state(exe,args)
  for d in ({'axis':'pressure','start':1e5,'end':1e6,'count':100,'spacing':'linear'},{'axis':'temperature','start':300,'end':400,'count':4,'spacing':'log'},{'axis':'pressure','start':1e6,'end':1e5,'count':3,'spacing':'linear'}):
   with self.assertRaises(ValueError):steam_saturation_table(exe,d)
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,exe);before=w.case_digest();rev=w.revision()
   r=w.steam_properties({'pressure':1e5,'temperature':500})
   self.assertEqual(r['native']['state']['phase'],'vapour');self.assertEqual(before,w.case_digest());self.assertEqual(rev,w.revision())
