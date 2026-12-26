import tempfile,unittest,time,json,copy
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver
def wait(w,ok=True):
 for _ in range(400):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase==('done' if ok else 'error'),list(w.logs)[-15:]
class FaceDraftTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.w=Workbench(self.t.name,find_solver());self.w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(self.w)
  self.original=self.w.cad_ref;self.cat=self.w.cad_workplanes();self.face=next(f for f in self.cat['faces'] if f['normal'][2]>.99)
  self.sketch={'mode':'rectangle','points':[[-10,-15],[10,15]],'center':None,'radius':0,'height':25,'snap':5,'closed':True,'plane':'XY','offset':0,'holes':[],'constraints':[],'lockWidth':True,'lockHeight':False}
  self.args={'action':'save','face_hash':self.cat['face_hash'],'face_id':self.face['id'],'operation':'cut','sketch':self.sketch,'expected_version':None}
 def save(self,**k):return self.w.face_drafts({**self.args,**k})['record']
 def restore(self,r):return self.w.face_drafts({'action':'restore','id':r['id'],'expected_version':r['version']})['record']
 def test_persistence_and_native_cut(self):
  w=self.w;w.save_sketch({'mode':'circle','center':[0,0],'radius':10,'height':20,'snap':5,'closed':True});xy=w.sketch_draft()
  r=self.save();self.assertEqual(r['sketch'],self.sketch);self.assertEqual(r['frame']['normal'],self.face['normal']);self.assertEqual(r['operation'],'cut');self.assertEqual(w.sketch_draft(),xy)
  w=Workbench(self.t.name,find_solver());self.w=w
  self.assertEqual(self.restore(r),r);self.assertEqual(w.sketch_draft(),xy)
  profile={'shape':'extrude','points':[[-10,-15],[10,-15],[10,15],[-10,15]],'height':r['sketch']['height']}
  w.cad_start('feature',{'operation':'face_extrude','face_id':r['face_id'],'face_hash':r['face_hash'],'mode':r['operation'],'profile':profile});wait(w)
  self.assertAlmostEqual(w.cad_meta()['volume_m3'],.000385,places=10)
  self.assertFalse(w.face_drafts({'action':'list'})['drafts'][0]['restorable'])
  with self.assertRaisesRegex(ValueError,'Stale'):self.restore(r)
  w.select_cad_revision(str(self.original.relative_to(w.project.folder)));self.assertEqual(self.restore(r),r)
 def test_open_constraint_validation_and_conflict(self):
  w=self.w;r=self.save()
  with self.assertRaisesRegex(ValueError,'changed'):self.save() # no lost write
  bad={**self.sketch,'holes':[{'x':0,'y':0,'radius':3}]}
  with self.assertRaises(ValueError):self.save(sketch=bad,expected_version=r['version'])
  self.assertEqual(self.restore(r),r)
  open_d={**self.sketch,'mode':'polygon','points':[[0,0],[10,0]],'closed':False,'lockWidth':False}
  r2=self.save(sketch=open_d,operation='join',expected_version=r['version']);self.assertEqual(self.restore(r2)['sketch']['points'],[[0,0],[10,0]])
  self.assertFalse(r2['sketch']['closed']);self.assertNotEqual(r2['version'],r['version'])
  poly={**open_d,'points':[[0,0],[20,0],[20,30],[0,30]],'closed':True,'constraints':[{'kind':'horizontal','edge':0},{'kind':'length','edge':0,'delta':20}]}
  r3=self.save(sketch=poly,expected_version=r2['version']);self.assertEqual(self.restore(r3)['sketch']['constraints'],poly['constraints'])
  bad=copy.deepcopy(poly);bad['constraints'][1]['delta']=21
  with self.assertRaises(ValueError):self.save(sketch=bad,expected_version=r3['version'])
  with self.assertRaisesRegex(ValueError,'changed'):w.face_drafts({'action':'discard','id':r['id'],'expected_version':r['version']})
  self.assertEqual(self.restore(r3),r3)
  w.face_drafts({'action':'discard','id':r3['id'],'expected_version':r3['version']})
  self.assertEqual(w.face_drafts({'action':'list'})['drafts'],[])
 def test_scope_bad_inputs_and_invalid_footprint(self):
  w=self.w
  for extra in ({'face_hash':'0'*64},{'face_id':True},{'frame':{}},{'operation':'union'},{'sketch':{**self.sketch,'closed':'true'}},{'sketch':{**self.sketch,'height':float('nan')}},{'sketch':{**self.sketch,'offset':1}},{'sketch':{**self.sketch,'points':[[0,0],[0,0]]}}):
   with self.subTest(extra=extra),self.assertRaises(ValueError):self.save(**extra)
  bad={**self.sketch,'points':[[55,-10],[70,10]]};r=self.save(sketch=bad)
  w.cad_start('feature',dict(operation='face_extrude',face_id=r['face_id'],face_hash=r['face_hash'],mode='cut',profile=dict(shape='extrude',points=[[55,-10],[70,-10],[70,10],[55,10]],height=25)));wait(w,False)
  self.assertEqual(w.cad_ref,self.original);self.assertEqual(self.restore(r),r)
  old=w.project.folder.name;w.change_project({'action':'new','template':'channel','name':'Other'});w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w)
  self.assertEqual(w.face_drafts({'action':'list'})['drafts'],[])
  with self.assertRaises(ValueError):self.restore(r)
  w.change_project({'action':'open','id':old});self.assertEqual(self.restore(r),r)
  w.phase='running'
  with self.assertRaisesRegex(ValueError,'current run'):w.face_drafts({'action':'list'})
 def test_multiple_faces_and_corrupt_store_protected(self):
  w=self.w;r1=self.save();side=next(f for f in self.cat["faces"] if f["planar"] and abs(f["normal"][0])>.99)
  r2=self.save(face_id=side["id"],operation="join")
  self.assertNotEqual(r1["id"],r2["id"]);self.assertEqual(len(w.face_drafts({"action":"list"})["drafts"]),2)
  w.face_drafts({"action":"discard","id":r1["id"],"expected_version":r1["version"]})
  self.assertEqual(self.restore(r2),r2)
  p=w.project.folder/"face-sketch-drafts.json";raw=p.read_text();p.write_text(raw.replace('"version": 1','"version": 99',1));bad=p.read_bytes()
  with self.assertRaisesRegex(ValueError,"original file preserved"):self.save()
  self.assertEqual(p.read_bytes(),bad);p.write_text(raw)
  self.assertEqual(self.restore(r2),r2)
