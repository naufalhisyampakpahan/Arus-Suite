import base64,tempfile,time,unittest,hashlib,json,subprocess
from pathlib import Path
from arus.core import find_solver
from arus.server import Workbench
from arus.native_surface import audit,count_stl,MAX_TRIANGLES
STL=b'''solid defective
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 10 0 0
vertex 0 10 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 10 0 0
vertex 20 0 0
endloop
endfacet
endsolid defective
'''
def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-10:]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class SurfaceAudit(unittest.TestCase):
 def test_actual_original_and_normalized(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());w.change_project({'action':'import','files':[{'name':'defective.stl','data':base64.b64encode(STL).decode()}],'units':'cm'})
   raw=w.project.folder/'defective.stl';normalized=w.cad_ref/'fluid.stl';before=[sha(raw),sha(normalized)];rev=w.revision()
   s=w.native_surface_status();self.assertEqual([x['id'] for x in s['variants']],['original','fluid'])
   r=w.native_surface_check({'variant':'original'});result=r['native']['result'];m=result['report'];self.assertFalse(result['clean']);self.assertEqual(m['triangles'],2);self.assertEqual(m['n_degenerate'],1);self.assertEqual(m['boundary_edges'],4);self.assertEqual(m['flipped_edges'],1);self.assertEqual(m['upper'],[.2,.1,0.]);self.assertEqual(r['source_units'],'cm')
   out=w.native_surface_check({'variant':'fluid'});self.assertEqual(out['source_units'],'mm');self.assertIsNotNone(out['native']['result']['report']['area'])
   self.assertEqual(before,[sha(raw),sha(normalized)]);self.assertEqual(rev,w.revision());self.assertFalse(w.cad_meta()['cad_valid'])
   print('ORIGINAL / NORMALIZED',m['n_degenerate'],out['native']['result']['report']['n_degenerate'],m['findings'],flush=True)
   for bad in ({'variant':'wall'},{'variant':'../outside'},{'variant':'original','scale':1},{'variant':'original','path':'elsewhere'}):
    with self.assertRaises(ValueError):w.native_surface_check(bad)
 def test_actual_CAD_box_and_direct_parity(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as out:
   w=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w)
   root=w.project.folder;rev=w.revision();f=w.cad_ref/'fluid.stl';wall=w.cad_ref/'wall.stl'
   original=[sha(f),sha(wall)]
   for variant,p in [('fluid',f),('wall',wall)]:
    r=w.native_surface_check({'variant':variant});native=json.loads(subprocess.run([str(w.exe),'call','mesh.surface','--input','-','--json','--quiet','--read-root',str(root),'--write-root',out],input=json.dumps({'input':str(p),'scale':.001}),text=True,capture_output=True,check=True,timeout=18).stdout)
    self.assertEqual(r['native'],native);self.assertTrue(native['result']['clean'])
    if variant=='fluid':self.assertEqual(native['result']['report']['triangles'],12);self.assertAlmostEqual(native['result']['report']['area'],.034);self.assertAlmostEqual(native['result']['report']['volume'],.0004)
   self.assertEqual(original,[sha(f),sha(wall)]);self.assertEqual(rev,w.revision())
   with self.assertRaises(ValueError):audit(w.exe,f,root,'mm','fluid',255)
   bad=root/'count.stl';bad.write_bytes(b'\0'*80+(MAX_TRIANGLES+1).to_bytes(4,'little')+b'\0'*50*(MAX_TRIANGLES+1))
   with self.assertRaisesRegex(ValueError,'15,000'):count_stl(bad,root)
