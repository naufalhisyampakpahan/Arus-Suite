"""Same STEP and target size, actual independent native candidate reports and safe apply."""
import tempfile,time,unittest,hashlib
from arus.server import Workbench
from arus.core import find_solver
from test_solver_audit import build_remediated_case,wait
def wait_study(w):
 for _ in range(500):
  if w.study_task is None:break
  time.sleep(.1)
 else:raise AssertionError('candidate study timeout')
 m=w.study_snapshot();assert m['status']=='done',m
 return m
class MeshCandidates(unittest.TestCase):
 def test_actual_compare_reject_and_apply(self):
  with tempfile.TemporaryDirectory() as td:
   w=Workbench(td,find_solver());build_remediated_case(w)
   old=w.cad_ref;original=w.result;run=w.out;case=w.case_digest();digest=w.mesh_digest();oldmesh=hashlib.sha256((old/'fluid.msh').read_bytes()).hexdigest()
   w.start_mesh_candidates({});
   with self.assertRaises(ValueError):w.guard_idle()
   m=wait_study(w);r=m['result']
   self.assertIs(w.result,original);self.assertEqual(w.out,run);self.assertEqual(w.mesh_digest(),digest);self.assertEqual(w.case_digest(),case)
   self.assertEqual(w.cad_ref,old);self.assertEqual(r['baseline']['cells'],1673);self.assertEqual(r['baseline']['skewness_above_0_9'],2)
   self.assertEqual(len(r['candidates']),3)
   self.assertIsNotNone(r['recommended']);best=next(x for x in r['candidates'] if x['id']==r['recommended'])
   self.assertTrue(best['eligible']);self.assertLess(best['skewness_max'],r['baseline']['skewness_max'])
   self.assertEqual(best['skewness_above_0_9'],0)
   rejected=next(x for x in r['candidates'] if not x['eligible'])
   with self.assertRaises(ValueError):w.apply_mesh_candidate({'study_id':m['id'],'candidate_id':rejected['id']})
   self.assertEqual(w.cad_ref,old)
   # A stale study/case is never applied.
   with self.assertRaises(ValueError):w.apply_mesh_candidate({'study_id':'stale','candidate_id':best['id']})
   restored=Workbench(td,find_solver());self.assertEqual(restored.study_snapshot()['result'],r)
   path=w.project.folder/'studies'/m['id']/best['id']/'fluid.msh';data=path.read_bytes();path.write_bytes(data+b'\n')
   with self.assertRaisesRegex(ValueError,'artifact changed'):w.apply_mesh_candidate({'study_id':m['id'],'candidate_id':best['id']})
   path.write_bytes(data)
   w.apply_mesh_candidate({'study_id':m['id'],'candidate_id':best['id']})
   self.assertEqual(w.case_digest(),case);self.assertNotEqual(w.mesh_digest(),digest);self.assertNotEqual(w.cad_ref,old);self.assertIsNone(w.result)
   self.assertEqual(hashlib.sha256((old/'fluid.msh').read_bytes()).hexdigest(),oldmesh);self.assertTrue((run/'result.json').is_file())
   self.assertEqual(hashlib.sha256((w.cad_ref/'fluid.msh').read_bytes()).hexdigest(),best['file_sha256'])
   self.assertEqual(w.quality_report['quality']['cells'],best['cells']);self.assertEqual(w.quality_report['quality']['skewness_above_0_9'],0)
   w.start('flow',2);wait(w);self.assertTrue(w.result['solves'][-1]['converged'])
   self.assertFalse((w.result['solves'][-1].get('remediation') or {}).get('changes'))
   print('Candidate native',r['baseline']['cells'],r['baseline']['skewness_max'],'->',best['cells'],best['skewness_max'],'iterations',w.result['solves'][-1]['iterations'],flush=True)
   new=w.cad_ref;newrun=w.out
   w.select_cad_revision(str(old.relative_to(w.project.folder)));self.assertEqual(w.out,run);self.assertEqual(w.result,original)
   w.select_cad_revision(str(new.relative_to(w.project.folder)));self.assertEqual(w.out,newrun);self.assertTrue(w.result['solves'][-1]['converged'])
 def test_reject_tradeoff_and_missing_metrics(self):
  from arus.mesh_candidates import eligibility
  a={'cells':1000,'negative_volumes':0,'inverted_faces':0,'volume_error_relative':.0001,'boundary_areas':{'inlet':1,'outlet':1},'min_volume':1e-9,'skewness_max':1.,'skewness_mean':.2,'skewness_above_0_9':4,'non_orthogonality_max':50.,'non_orthogonality_mean':20.,'non_orthogonal_above_70':0}
  self.assertFalse(eligibility(a,{**a,'skewness_max':.8,'non_orthogonality_max':51.})[0])
  self.assertFalse(eligibility(a,{**a,'skewness_max':.8,'boundary_areas':{'inlet':2,'outlet':1}})[0])
  self.assertFalse(eligibility(a,{**a,'skewness_max':.8,'inverted_faces':1})[0])
  self.assertFalse(eligibility(a,dict(a))[0]);missing=dict(a);missing.pop('skewness_max');self.assertFalse(eligibility(a,missing)[0])
  self.assertTrue(eligibility(a,{**a,'skewness_max':.8})[0])
