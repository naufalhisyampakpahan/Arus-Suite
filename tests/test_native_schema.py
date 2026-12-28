"""Original schema parity, exact metadata, pagination and source guards."""
import json,subprocess,tempfile,unittest,hashlib
from arus.core import find_solver
from arus.native_schema import browse,index_native
from arus.server import Workbench
class NativeSchema(unittest.TestCase):
 def test_actual_native_index_and_detail(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());rev=w.revision();original=w.project.case.read_bytes();a=w.native_schema({'mode':'inventory'});sha=a['schema_sha256']
   self.assertEqual((a['sections'],a['definitions'],a['indexed_nodes']),(50,283,2758));self.assertEqual(len(a['groups']),333)
   direct=json.loads(subprocess.run([str(w.exe),'call','case.schema','--json','--quiet'],capture_output=True,text=True,check=True,timeout=12).stdout)['result']
   raw=w.native_schema({'mode':'raw','schema_sha256':sha});self.assertEqual(raw['native'],direct);self.assertEqual(sha,hashlib.sha256(json.dumps(direct,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest())
   def search(query='',scope='all',group='',offset=0,limit=25):return w.native_schema({'mode':'search','schema_sha256':sha,'scope':scope,'group':group,'query':query,'offset':offset,'limit':limit})
   page=search('max_iterations');self.assertEqual(page['rows'][0]['path'],'Settings.max_iterations')
   e=w.native_schema({'mode':'detail','schema_sha256':sha,'pointer':page['rows'][0]['pointer']})
   self.assertEqual(e['schema'],direct['schema']['$defs']['Settings']['properties']['max_iterations']);self.assertEqual(e['entry']['meta']['default'],2000);self.assertIs(e['entry']['meta']['x-runtime'],True)
   fluid=search(scope='section',group='fluid');self.assertEqual(fluid['rows'][0]['meta']['$ref'],'#/$defs/FluidSection')
   f=w.native_schema({'mode':'detail','schema_sha256':sha,'pointer':'#/$defs/FluidSection'});self.assertEqual(f['schema'],direct['schema']['$defs']['FluidSection'])
   density=search('density','definition','FluidSection')['rows'];p=next(r for r in density if r['path']=='FluidSection.density')
   detail=w.native_schema({'mode':'detail','schema_sha256':sha,'pointer':p['pointer']});self.assertEqual(detail['schema'],direct['schema']['$defs']['FluidSection']['properties']['density'])
   first=search(limit=40);second=search(offset=40,limit=40);self.assertEqual(first['matched'],2758);self.assertTrue(set(x['pointer'] for x in first['rows']).isdisjoint(x['pointer'] for x in second['rows']))
   self.assertEqual(w.project.case.read_bytes(),original);self.assertEqual(w.revision(),rev);self.assertEqual(a['revision_token'],rev)
   print('NATIVE SCHEMA PARITY',a['sections'],a['definitions'],a['indexed_nodes'],sha,flush=True)
 def test_reject_stale_and_invalid(self):
  exe=find_solver();a=browse(exe,{'mode':'inventory'});sha=a['schema_sha256'];q={'mode':'search','schema_sha256':sha,'scope':'all','group':'','query':'','offset':0,'limit':25}
  for bad in ({'schema_sha256':'stale'},{'scope':'all','group':'FluidSection'},{'limit':41},{'offset':True},{'query':'x'*121},{'path':'/tmp/private'}):
   with self.assertRaises(ValueError):browse(exe,{**q,**bad})
  with self.assertRaises(ValueError):browse(exe,{'mode':'detail','schema_sha256':sha,'pointer':'/tmp/private'})
  with self.assertRaises(ValueError):index_native({'format':'foehncraft.schema','format_version':'1.0','foehncraft_version':'2.3.0','schema':{'properties':{'x':{'$ref':'https://outside.test/a'}},'$defs':{'y':{}}}})
