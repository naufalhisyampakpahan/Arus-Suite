import tempfile,time,unittest,json,math
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver
from arus.post import series
def wait(w):
 for _ in range(500):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-15:]
class PostTest(unittest.TestCase):
 def test_transient_frames_real_data(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'new','name':'Native transient','template':'heated-channel'})
   w.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.05,'steps':8,'fields_every':2});w.start('flow',2);wait(w)
   s=w.snapshot();frames=s['timeline'];self.assertEqual([f['step'] for f in frames],[2,4,6,8]);self.assertAlmostEqual(frames[-1]['time'],.4)
   self.assertEqual(len(s['residuals']),8);self.assertAlmostEqual(s['residuals'][-1]['time'],.4)
   self.assertEqual(frames[-1]['file'],'fields.vtkhdf')
   a=w.view({'frame':0,'field':'temperature','mode':'slice'});b=w.view({'frame':3,'field':'temperature','mode':'slice'})
   self.assertEqual(a['range'],b['range']);self.assertNotEqual(a['values'],b['values']);self.assertAlmostEqual(a['frame']['time'],.1)
   for field in ('speed','pressure'):
    va=w.view({'frame':0,'field':field,'streams':True});vb=w.view({'frame':3,'field':field,'streams':True})
    self.assertEqual(va['range'],vb['range']);self.assertNotEqual(va['values'],vb['values']);self.assertTrue(va['streamlines'] and vb['streamlines'])
   p={'field':'temperature','start':[.1,.02,.02],'end':[.1,.039,.02],'count':21}
   a=w.sample(dict(p,frame=0));b=w.sample(dict(p,frame=3));self.assertTrue(all(x['value'] is not None for x in a['samples']));self.assertGreater(b['samples'][-1]['value'],a['samples'][-1]['value'])
   self.assertIsNone(w.sample({'field':'temperature','start':[3,3,3],'frame':0})['samples'][0]['value'])
   self.assertEqual(len(w.sample({'field':'temperature','start':[.1,.02,.02]})['samples']),1)
   with self.assertRaises(ValueError):w.view({'frame':99,'field':'temperature'})
   with self.assertRaises(ValueError):w.sample(dict(p,count=502,frame=0))
   print('REAL SERIES',[(x['step'],x['time']) for x in frames], 'range', w.view({'frame':3,'field':'temperature'})['range'],'wall probe',a['samples'][-1]['value'],b['samples'][-1]['value'])
   out=w.out;w2=Workbench(t,find_solver());self.assertEqual(w2.snapshot()['timeline'],frames);self.assertEqual(w2.sample(dict(p,frame=0)),a)
   w2.edit({'action':'time','transient':True,'scheme':'bdf1','dt':.05,'steps':8,'fields_every':1});self.assertEqual(w2.snapshot()['timeline'],[])
   with self.assertRaises(ValueError):w2.sample(dict(p,frame=0))
 def test_series_path_constraint(self):
  with tempfile.TemporaryDirectory() as t:
   d=Path(t);(d/'fields.vtkhdf').touch()
   (d/'series.json').write_text(json.dumps({'format':'foehncraft.series','format_version':1,'entries':[{'step':1,'time':.1,'files':{'fields':'../fields.vtkhdf'}},{'step':2,'time':.2,'files':{'fields':'fields.vtkhdf'}}]}))
   self.assertEqual(len(series(d)),1)
if __name__=='__main__':unittest.main(verbosity=2)
