"""Original native pressure-solver verification, failed-checks and parity."""
import tempfile,json,subprocess,unittest
from pathlib import Path
from arus.server import Workbench
from arus.core import find_solver
from arus.native_poisson import run_poisson
OPTIONS={'preset':'standard','solvers':['amg','amg-double','jacobi'],'backends':['cpu','cpu-serial'],'threads':2,'repeat':1,'max_iteration_ratio':1.5}
class NativePoisson(unittest.TestCase):
 def test_actual_standard_and_independent_parity(self):
  with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory() as td:
   w=Workbench(t,find_solver());rev=w.revision();raw=w.project.case.read_bytes();r=w.native_poisson(OPTIONS);self.assertEqual(r['status'],'finished');self.assertEqual(r['exit_code'],0);self.assertEqual(len(r['native']['solves']),18);self.assertEqual(r['native']['iteration_ratios'],[['amg',1.1],['amg-double',1.1]])
   cells={row['cells'] for row in r['native']['solves']};self.assertEqual(cells,{512,4096,32768})
   self.assertTrue(all(row['true_residual']<=1e-10 for row in r['native']['solves']));self.assertTrue(all(row['bitwise_to_first_backend'] is True for row in r['native']['solves'] if row['backend']=='cpu-serial'))
   c=Path(td)/'direct.toml';c.write_text(r['case_toml']);out=Path(td)/'out';args={'case':str(c),'out':str(out),'threads':2,'repeat':1,'levels':[1,2,3],'solvers':OPTIONS['solvers'],'backends':OPTIONS['backends']}
   p=subprocess.run([str(w.exe),'call','study.poisson','--json','--quiet','--read-root',td,'--write-root',td,'--input','-'],input=json.dumps(args),capture_output=True,text=True,check=True,timeout=25)
   direct=json.loads((out/'poisson.json').read_text());keys=('level','cells','solver','backend','iterations','true_residual','diff_to_reference','bitwise_to_first_backend')
   self.assertEqual([[row[k] for k in keys] for row in r['native']['solves']],[[row[k] for k in keys] for row in direct['solves']])
   self.assertEqual(w.revision(),rev);self.assertEqual(w.project.case.read_bytes(),raw);self.assertIsNone(w.out)
   print('NATIVE PRESSURE LAB',r['native']['iteration_ratios'],[(x['cells'],x['iterations']) for x in r['native']['solves'] if x['solver']=='jacobi' and x['backend']=='cpu'],flush=True)
 def test_failed_checks_and_guards(self):
  exe=find_solver();d={**OPTIONS,'preset':'light','solvers':['amg','jacobi'],'backends':['cpu']}
  r=run_poisson(exe,d,1000);self.assertEqual(r['status'],'failed-checks');self.assertEqual(r['exit_code'],2);self.assertEqual(r['native']['iteration_ratios'],[['amg',5.5]]);self.assertIn('ratio 5.50',r['native']['failures'][0]);self.assertEqual(len(r['native']['solves']),6)
  for bad in ({'threads':0},{'repeat':4},{'max_iteration_ratio':11},{'solvers':['hypre']},{'backends':['cuda']},{'preset':'huge'},{'case':'/tmp/foreign'}):
   with self.assertRaises(ValueError):run_poisson(exe,{**OPTIONS,**bad},1000)
  with self.assertRaisesRegex(ValueError,'RAM'):run_poisson(exe,OPTIONS,300)
