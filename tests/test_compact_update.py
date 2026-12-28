"""Private offline updater: payload integrity, supported baselines and project preservation."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("update",Path(__file__).parents[1]/"ci/windows/update/apply_update.py")
update=importlib.util.module_from_spec(spec);spec.loader.exec_module(update)
class CompactUpdate(unittest.TestCase):
    def test_supported_baselines_and_preservation(self):
        for version in update.KNOWN_MARKERS[:-1]:
            with self.subTest(version=version),tempfile.TemporaryDirectory() as t:
                root=Path(t)/"app";payload=Path(t)/"payload"
                for base,text in ((root,version),(payload,update.KNOWN_MARKERS[-1])):
                    (base/"web").mkdir(parents=True);(base/"arus").mkdir()
                    (base/"web/app.js").write_text(text);(base/"arus/main.py").write_text(text)
                (root/"project.toml").write_text("name='untouched'")
                manifest={f.relative_to(payload).as_posix():update.digest(f) for f in payload.rglob("*") if f.is_file()}
                backup=update.apply_files(root,payload,manifest)
                self.assertEqual((backup/"web/app.js").read_text(),version)
                self.assertEqual((root/"web/app.js").read_text(),update.KNOWN_MARKERS[-1])
                self.assertEqual((root/"project.toml").read_text(),"name='untouched'")
                with self.assertRaisesRegex(ValueError,"only applies"):
                    update.apply_files(root,payload,manifest)
                (payload/"web/app.js").write_text("tampered")
                with self.assertRaisesRegex(ValueError,"integrity"):
                    update.apply_files(root,payload,manifest)
    def test_unexpected_file(self):
        with tempfile.TemporaryDirectory() as t:
            payload=Path(t);(payload/"web").mkdir();(payload/"arus").mkdir()
            (payload/"web/app.js").write_text("a");(payload/"arus/main.py").write_text("b")
            manifest={f.relative_to(payload).as_posix():update.digest(f) for f in payload.rglob("*") if f.is_file()}
            (payload/"extra.txt").write_text("extra")
            with self.assertRaisesRegex(ValueError,"Unexpected"):
                update.verify_payload(payload,manifest)

    def test_malicious_paths_symlinks_and_rollback(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"app";payload=Path(t)/"payload"
            for base,text in ((root,update.KNOWN_MARKERS[0]),(payload,update.KNOWN_MARKERS[-1])):
                (base/"web").mkdir(parents=True);(base/"arus").mkdir();(base/"web/app.js").write_text(text);(base/"arus/main.py").write_text(text)
            manifest={f.relative_to(payload).as_posix():update.digest(f) for f in payload.rglob("*") if f.is_file()}
            for rel in ("../escape", "web/../arus/main.py", "C:/foreign", "web\\path.py", "/foreign"):
                with self.assertRaises(ValueError):update.verify_payload(payload,{**manifest,rel:"0"*64})
            if os.name!="nt":
                (payload/"web/link.js").symlink_to(payload/"web/app.js")
                with self.assertRaisesRegex(ValueError,'symlink'):update.verify_payload(payload,{**manifest,"web/link.js":update.digest(payload/"web/app.js")})
                (payload/"web/link.js").unlink()
            actual=update.os.replace
            def fail_once(a,b):
                if Path(b)==root/"web" and Path(a).parent.name.startswith("arus-update-"):raise OSError("simulated interruption")
                return actual(a,b)
            with patch.object(update.os,"replace",side_effect=fail_once),self.assertRaises(OSError):update.apply_files(root,payload,manifest)
            self.assertEqual((root/"web/app.js").read_text(),update.KNOWN_MARKERS[0]);self.assertEqual((root/"arus/main.py").read_text(),update.KNOWN_MARKERS[0])
