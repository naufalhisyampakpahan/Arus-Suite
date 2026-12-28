import hashlib,math,tempfile,unittest
from arus.server import Workbench
from arus.core import find_solver
from arus.advanced_datums import normalize
from tests.test_native_datums import wait
P={'shape':'plane','point':[1,.25,.25],'normal':[1,1,0]}
D={'shape':'disc','point':[1,.25,.25],'normal':[1,0,0],'radius':.1}
R={'shape':'rectangle','point':[1,.25,.25],'normal':[1,0,0],'up':[0,0,1],'width':.2,'height':.2}
B={'shape':'boundary','boundary':'xmin'}
X={'shape':'box','lower':[.7,.1,.1],'upper':[1.3,.4,.4]}
C={'shape':'cylinder','start':[.7,.25,.25],'end':[1.3,.25,.25],'radius':.1}
class AdvancedDatums(unittest.TestCase):
 def test_actual_native_six_shapes(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
   def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
   hashes={p.name:digest(p) for p in w.out.iterdir() if p.is_file()};case=digest(w.project.case);rev=w.revision()
   a=w.native_advanced_datums({'datums':[P,D,R,B]});z=w.native_advanced_datums({'datums':[X,C]})
   self.assertEqual(a['source_sha256'],z['source_sha256']);self.assertEqual(a['native_tool'],'post.datums')
   p,d,r,b=a['datums'];x,c=z['datums']
   self.assertAlmostEqual(p['values']['area'],.25*math.sqrt(2),places=12);self.assertGreater(p['values']['mass_flow'],0);self.assertAlmostEqual(p['values']['mass_flow'],.02997863726552617,places=10)
   self.assertAlmostEqual(d['values']['area'],math.pi*.1**2);self.assertAlmostEqual(r['values']['area'],.04);self.assertGreater(d['values']['cut_error'],.4);self.assertGreater(r['values']['cut_error'],.3)
   self.assertTrue(b['exact']);self.assertAlmostEqual(b['values']['mass_flow'],-.03,places=10);self.assertTrue(all(not q['exact'] for q in [p,d,r,x,c]));self.assertAlmostEqual(x['nominal']['volume_m3'],.054);self.assertAlmostEqual(c['nominal']['volume_m3'],math.pi*.01*.6);self.assertAlmostEqual(x['values']['volume'],1/24);self.assertAlmostEqual(c['values']['volume'],1/24)
   reverse=w.native_advanced_datums({'datums':[{**P,'normal':[-1,-1,0]}]})['datums'][0];self.assertAlmostEqual(reverse['values']['mass_flow'],-p['values']['mass_flow'],places=10)
   self.assertEqual(rev,w.revision());self.assertEqual(case,digest(w.project.case));self.assertEqual(hashes,{p.name:digest(p) for p in w.out.iterdir() if p.is_file()})
   print('NATIVE ADVANCED DATUMS',[(v['shape'],v['nominal'],v['exact'],v['values']) for v in [p,d,r,b,x,c]],flush=True)
   w.edit({'action':'solve','iterations':777,'tolerance':1e-5})
   with self.assertRaises(ValueError):w.native_advanced_datums({'datums':[P]})
 def test_strict_geometry_bounds(self):
  bounds=(0,2,0,.5,0,.5)
  for bad in [[],[P]*5,[{**P,'normal':[0,0,0]}],[{**P,'point':[2.1,.25,.25]}],[{**D,'radius':.3}],[{**R,'up':[1,0,0]}],[{**R,'width':1}],[{**B,'boundary':'../../file'}],[{**X,'upper':[.1,.4,.4]}],[{**C,'end':C['start']}],[{**C,'radius':.3}],[{**D,'radius':True}],[{**P,'extra':'foo'}],[{**P,'normal':[float('nan'),0,1]}]]:
   with self.subTest(bad=bad),self.assertRaises(ValueError):normalize({'datums':bad},bounds,['xmin'])
  out=normalize({'datums':[{**R,'normal':[2,0,0],'up':[1,0,4]}]},bounds,['xmin'])[0][1];self.assertEqual(out['normal'],[1,0,0]);self.assertEqual(out['up'],[0,0,1])
