"""Project ZIP import must leave the previous workspace intact on failure."""
import base64
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from arus.bundle import export_bundle
from arus.core import ROOT, atomic_write
from arus.server import Workbench


def request(data):
    return {
        "action": "import",
        "files": [{"name": "case.zip", "data": base64.b64encode(data).decode()}],
    }


def replace_member(data, name, replacement):
    """Replace or omit one member in a genuine example export."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(buffer, "w") as target:
        for member in source.infolist():
            if member.filename == name:
                if replacement is not None:
                    target.writestr(member, replacement)
            else:
                target.writestr(member, source.read(member))
    return buffer.getvalue()


class BundleTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workbench = Workbench(self.root, None)
        self.workbench.change_project({"action": "new", "name": "Keep this case", "template": "channel"})
        self.project = self.workbench.project
        self.pointer = (self.root / "last-project.json").read_bytes()
        self.case = self.project.case.read_bytes()
        self.manifest = (self.project.folder / "project.arus.json").read_bytes()
        self.cad_ref = self.workbench.cad_ref
        self.folders = set(self.root.iterdir())
        self.projects = self.workbench.project_list()
        # These stand for existing in-memory result/log state. Rejection must
        # not pair it with another project or discard it.
        self.result = {"old": True}
        self.workbench.result = self.result
        self.workbench.phase = "done"
        self.workbench.logs.append("Previous project result")
        self.bundle = export_bundle(ROOT / "examples/elbow/case.toml")

    def assert_previous_unchanged(self):
        self.assertIs(self.workbench.project, self.project)
        self.assertEqual(self.project.case.read_bytes(), self.case)
        self.assertEqual((self.project.folder / "project.arus.json").read_bytes(), self.manifest)
        self.assertEqual(self.workbench.cad_ref, self.cad_ref)
        self.assertEqual((self.root / "last-project.json").read_bytes(), self.pointer)
        self.assertEqual(set(self.root.iterdir()), self.folders)
        self.assertEqual(self.workbench.project_list(), self.projects)
        self.assertIs(self.workbench.result, self.result)
        self.assertEqual(self.workbench.phase, "done")
        self.assertIn("Previous project result", self.workbench.logs)

    def test_invalid_cad_metadata_keeps_previous_project(self):
        for metadata in (b"{", b"[]", b'{"cad_valid":true}', b'{"parameters":[]}', b'{"parameters":{"shape":"unknown"}}'):
            with self.subTest(metadata=metadata):
                with self.assertRaisesRegex(ValueError, "Invalid CAD metadata in imported ZIP"):
                    self.workbench.change_project(request(replace_member(self.bundle, "cad-meta.json", metadata)))
                self.assert_previous_unchanged()

    def test_invalid_archive_leaves_no_partial_project(self):
        with self.assertRaises(zipfile.BadZipFile):
            self.workbench.change_project(request(b"not a zip"))
        self.assert_previous_unchanged()

    def test_missing_mesh_and_invalid_manifest_preserve_previous(self):
        for name, replacement, error in (
            ("fluid.msh", None, "Mesh file not found"),
            ("manifest.arus.json", b'{"case":"absent.toml"}', "Invalid bundle case manifest"),
        ):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, error):
                    self.workbench.change_project(request(replace_member(self.bundle, name, replacement)))
                self.assert_previous_unchanged()

    def test_selection_write_failure_discards_candidate(self):
        def reject_pointer(path, text):
            if Path(path) == self.root / "last-project.json":
                raise OSError("simulated selection write failure")
            atomic_write(path, text)

        with patch("arus.server.atomic_write", side_effect=reject_pointer):
            with self.assertRaisesRegex(OSError, "simulated selection write failure"):
                self.workbench.change_project(request(self.bundle))
        self.assert_previous_unchanged()

    def test_first_import_failure_does_not_create_selection(self):
        with tempfile.TemporaryDirectory() as fresh:
            root = Path(fresh)
            workbench = Workbench(root, None)
            project = workbench.project
            folders = set(root.iterdir())
            self.assertFalse((root / "last-project.json").exists())
            with self.assertRaises(zipfile.BadZipFile):
                workbench.change_project(request(b"not a zip"))
            self.assertIs(workbench.project, project)
            self.assertEqual(set(root.iterdir()), folders)

    def test_valid_bundle_switches_project_and_clears_old_result(self):
        # A rejected attempt must not prevent a later successful retry.
        with self.assertRaises(zipfile.BadZipFile):
            self.workbench.change_project(request(b"not a zip"))
        self.assert_previous_unchanged()
        self.workbench.change_project(request(self.bundle))
        self.assertIsNot(self.workbench.project, self.project)
        self.assertEqual(self.workbench.project.case.read_bytes(),
                         (ROOT / "examples/elbow/case.toml").read_bytes())
        self.assertEqual(self.project.case.read_bytes(), self.case)
        self.assertEqual(json.loads((self.root / "last-project.json").read_text())["id"],
                         self.workbench.project.folder.name)
        self.assertEqual(len(self.workbench.project_list()), len(self.projects) + 1)
        self.assertTrue(self.workbench.cad_meta()["mesh_ready"])
        self.assertIsNone(self.workbench.result)
        self.assertEqual(self.workbench.phase, "idle")

    def test_failed_import_preserves_existing_cad_project(self):
        self.workbench.change_project(request(self.bundle))
        active = self.workbench.project
        cad_ref = self.workbench.cad_ref
        before = {p.relative_to(active.folder): p.read_bytes()
                  for p in active.folder.rglob("*") if p.is_file()}
        folders = set(self.root.iterdir())
        pointer = (self.root / "last-project.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "Invalid CAD metadata"):
            self.workbench.change_project(request(replace_member(self.bundle, "cad-meta.json", b"{")))
        self.assertIs(self.workbench.project, active)
        self.assertEqual(self.workbench.cad_ref, cad_ref)
        self.assertTrue(self.workbench.cad_meta()["mesh_ready"])
        self.assertEqual(set(self.root.iterdir()), folders)
        self.assertEqual((self.root / "last-project.json").read_bytes(), pointer)
        self.assertEqual({p.relative_to(active.folder): p.read_bytes()
                          for p in active.folder.rglob("*") if p.is_file()}, before)
        reopened = Workbench(self.root, None)
        self.assertEqual(reopened.project.case, active.case)
        self.assertEqual(reopened.cad_ref, cad_ref)
