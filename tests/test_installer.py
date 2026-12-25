import tempfile,unittest
from pathlib import Path
from ci.install import acquire,ASSETS
class InstallerGuards(unittest.TestCase):
 def test_corrupt_solver_never_published(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);bad=root/"invalid";bad.write_bytes(b"not a verified archive")
   for system in ASSETS:
    dest=root/system
    with self.assertRaisesRegex(ValueError,"SHA256 mismatch"):acquire(system,dest,bad)
    self.assertFalse((dest/ASSETS[system][2]).exists())
    self.assertEqual(list(dest.iterdir()),[])
if __name__=="__main__":unittest.main(verbosity=2)
