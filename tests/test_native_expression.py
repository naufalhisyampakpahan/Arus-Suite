"""Native D53 compiler parity, numeric values, null holes and strict scope."""
import json,math,subprocess,tempfile,unittest
from arus.core import find_solver
from arus.server import Workbench
from arus.native_expression import evaluate
class NativeExpression(unittest.TestCase):
 def test_native_parity_and_no_mutation(self):
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());raw=w.project.case.read_bytes();rev=w.revision();points=[[x,0,0,x/4] for x in range(8)]
   a={'source':'A*sin(pi*t)+B*x','allowed':'xt','constants':{'A':2.0,'B':.5},'points':points}
   report=w.native_expression(a);self.assertEqual(report['uses'],'xt');self.assertEqual(report['finite_count'],8);self.assertEqual(report['undefined_count'],0)
   p=subprocess.run([str(w.exe),'call','expression.eval','--json','--quiet','--input','-'],input=json.dumps({'source':a['source'],'allowed':'xt','env':'[constants]\nA=2.0\nB=0.5','points':points}),capture_output=True,text=True,timeout=12,check=True)
   native=json.loads(p.stdout);self.assertEqual(report['native'],native)
   for v,x in zip(report['samples'],range(8)):self.assertAlmostEqual(v['value'],2*math.sin(math.pi*x/4)+.5*x,places=12)
   self.assertEqual(w.project.case.read_bytes(),raw);self.assertEqual(w.revision(),rev);self.assertEqual(report['revision_token'],rev)
 def test_native_errors_null_and_validation(self):
  exe=find_solver();p={'source':'1/(x-x*x)','allowed':'x','constants':{},'points':[[x,0,0,0] for x in (0,.5,1,1.5,2)]}
  a=evaluate(exe,p);self.assertEqual([v['value'] for v in a['samples']],[None,4,None,-4/3,-.5]);self.assertEqual(a['undefined_count'],2);self.assertEqual(a['finite_count'],3)
  r=evaluate(exe,{**p,'source':'x+t'});self.assertEqual(r['native']['status'],'error');self.assertEqual(r['native']['diagnostics'][0]['code'],'EXPR003');self.assertEqual(r['samples'],[]);self.assertIsNone(r['min'])
  only=evaluate(exe,{**p,'source':'1/(x-x)'});self.assertEqual(only['undefined_count'],5);self.assertIsNone(only['min']);self.assertIsNone(only['max'])
  const=evaluate(exe,{**p,'source':'A','allowed':'','constants':{'A':3}});self.assertEqual(const['uses'],'');self.assertEqual(const['min'],3)
  for bad in ({'env':'[tables]'}, {'source':'"/tmp/secret"'},{'source':'x'*513},{'source':'('*33+'x'+')'*33},{'allowed':'xx'},{'constants':{'x':1}},{'constants':{'A':True}},{'constants':{'A':1e30}},{'points':[[0,0,0]]},{'points':[[0,False,0,0]]},{'points':[[0,0,0,1e10]]},{'points':p['points']*26}):
   with self.subTest(bad=bad),self.assertRaises(ValueError):evaluate(exe,{**p,**bad})
