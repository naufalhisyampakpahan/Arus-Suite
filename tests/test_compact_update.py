"""Private offline updater: payload integrity, supported baselines and project preservation."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("update",Path(__file__).parents[1]/"ci/windows/update/apply_update.py")
update=importlib.util.module_from_spec(spec);spec.loader.exec_module(update)
class CompactUpdate(unittest.TestCase):
    def test_supported_baselines_and_preservation(self):
        for version in ("ARUS SUITE 1.2 PREVIEW","ARUS SUITE 1.3 CAD PREVIEW","ARUS SUITE 1.4 CAD PREVIEW","ARUS SUITE 1.5 CAPABILITY PREVIEW","ARUS SUITE 1.6 SKETCH PREVIEW","ARUS SUITE 1.7 CONSTRAINT PREVIEW","ARUS SUITE 1.8 MESH PREVIEW","ARUS SUITE 1.9 QUALITY PREVIEW","ARUS SUITE 2.0 FACE PREVIEW","ARUS SUITE 2.1 AUDIT PREVIEW","ARUS SUITE 2.2 MESH PREVIEW","ARUS SUITE 2.3 IF97 PREVIEW","ARUS SUITE 2.4 DIMENSION PREVIEW","ARUS SUITE 2.5 INSPECTOR PREVIEW","ARUS SUITE 2.6 RESOURCE PREVIEW","ARUS SUITE 2.7 FACE DRAFT PREVIEW"):
            with self.subTest(version=version),tempfile.TemporaryDirectory() as t:
                root=Path(t)/"app";payload=Path(t)/"payload"
                for base,text in ((root,version),(payload,"ARUS SUITE 2.8 RESULT PAGE PREVIEW")):
                    (base/"web").mkdir(parents=True);(base/"arus").mkdir()
                    (base/"web/app.js").write_text(text);(base/"arus/main.py").write_text(text)
                (root/"project.toml").write_text("name='untouched'")
                manifest={f.relative_to(payload).as_posix():update.digest(f) for f in payload.rglob("*") if f.is_file()}
                backup=update.apply_files(root,payload,manifest)
                self.assertEqual((backup/"web/app.js").read_text(),version)
                self.assertEqual((root/"web/app.js").read_text(),"ARUS SUITE 2.8 RESULT PAGE PREVIEW")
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
