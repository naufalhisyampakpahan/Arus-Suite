import tempfile,time,unittest
from arus.server import Workbench
from arus.core import find_solver
def wait(w):
    for _ in range(400):
        if w.phase!="running":return
        time.sleep(.1)
    raise AssertionError("Run timed out")
class DiagnosticResults(unittest.TestCase):
    def test_failed_native_checks_are_viewable_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            w=Workbench(tmp,find_solver())
            w.edit({"action":"solve","iterations":1,"tolerance":1e-12})
            w.start("flow",2);wait(w)
            self.assertEqual(w.phase,"diagnostic",list(w.logs)[-8:])
            self.assertFalse(w.result["solves"][-1]["converged"])
            self.assertEqual(w.result["exit_code"],2)
            self.assertEqual(w.result["solves"][-1]["iterations"],1)
            self.assertTrue(w.grid)
            self.assertEqual(w.pipeline()["post"]["state"],"warning")
            self.assertIn(b"DIAGNOSTIC ONLY",w.report())
            self.assertTrue(w.view({"field":"speed","mode":"surface"})["positions"])
            old=w.out.name;w2=Workbench(tmp,find_solver())
            self.assertEqual(w2.phase,"diagnostic")
            self.assertEqual(w2.out.name,old)
            self.assertEqual(w2.pipeline()["post"]["state"],"warning")
            w2.edit({"action":"solve","iterations":1000,"tolerance":1e-5})
            self.assertEqual(w2.pipeline()["post"]["state"],"stale")
            w2.start("flow",2);wait(w2)
            self.assertEqual(w2.phase,"done")
            self.assertTrue(w2.result["solves"][-1]["converged"])
            self.assertEqual(w2.pipeline()["post"]["state"],"ready")
if __name__=="__main__":unittest.main()
