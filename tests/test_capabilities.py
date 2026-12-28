import unittest
from arus.capabilities import parse,capabilities
from arus.core import find_solver
class CapabilityTests(unittest.TestCase):
    def test_actual_solver(self):
        result=capabilities(find_solver())
        self.assertEqual(result["version"],"2.3.0")
        self.assertEqual(len(result["tools"]),61)
        self.assertEqual(len(result["categories"]),23)
        by_id={r["id"]:r for r in result["tools"]}
        self.assertEqual(by_id["flow.run"]["status"],"workflow")
        self.assertEqual(by_id["materials.steam"]["status"],"workflow")
        for tool in ("system.info","system.backends","diag.codes","case.schema","case.resolve","case.upgrade","case.estimate","result.page","mesh.surface"):
            self.assertEqual(by_id[tool]["status"],"workflow")
        self.assertEqual(by_id["chemistry.reactor"]["status"],"unverified");self.assertEqual(by_id["radiation.mie"]["status"],"partial");self.assertEqual(by_id["body.springcurve"]["status"],"partial");self.assertEqual(by_id["body.run"]["status"],"partial");self.assertEqual(by_id["session.open"]["status"],"partial");self.assertEqual(by_id["journal.replay"]["status"],"partial")
        self.assertEqual(by_id["study.poisson"]["status"],"partial");self.assertEqual(by_id["expression.eval"]["status"],"partial");self.assertEqual(by_id["post.datums"]["status"],"partial");self.assertEqual(by_id["post.derive"]["status"],"partial")
    def test_version_mismatch_and_duplicate(self):
        row={"id":"flow.run","category":"flow","summary":"Run","action":"write"}
        version={"format":"foehn.tool-catalogue","version":1,"foehncraft_version":"2.4.0","tools":[row]}
        self.assertEqual(parse(version)["tools"][0]["status"],"unverified")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            parse({**version,"tools":[row,row]})
        with self.assertRaisesRegex(ValueError,"format"):
            parse({"format":"wrong"})
        with self.assertRaisesRegex(ValueError,"Malformed"):
            parse({**version,"tools":[{**row,"id":None}]})
    def test_missing_engine(self):
        with self.assertRaisesRegex(ValueError,"Select"):
            capabilities(None)
