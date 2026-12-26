"""Malformed handoff documents must be refused, never crash the importer."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from core.safe_archive import ArchiveError
from services.project_bundle import read_bundle, validate_manifest, write_bundle


def manifest(kind="audiobook"):
    document = {"script": "A test manuscript."}
    if kind == "dub":
        document = {
            "duration": 1,
            "targets": [{"code": "en", "name": "English"}],
            "source": "assets/source.wav",
            "segments": [{"text": "Test", "start": 0, "end": 1}],
        }
    return {
        "format": "voicestudio.project", "version": 1, "kind": kind,
        "title": "Test", "document": document,
        "assets": [{"path": "assets/source.wav", "size": 0, "sha256": "0" * 64}],
        "voices": [{"id": "voice", "metadata": {}, "reference": "assets/source.wav"}],
    }


class ManifestTypeTests(unittest.TestCase):
    def assert_refused(self, value):
        with self.assertRaises(ArchiveError) as caught:
            validate_manifest(value)
        self.assertEqual(caught.exception.status, 400)

    def test_invalid_identity_and_references_are_refused(self):
        for invalid in ([], {}):
            value = manifest()
            value["kind"] = invalid
            with self.subTest(field="kind", invalid=invalid):
                self.assert_refused(value)
            for field in ("reference", "pcm", "preview", "locked"):
                with self.subTest(field=field, invalid=invalid):
                    value = manifest()
                    value["voices"][0][field] = invalid
                    self.assert_refused(value)
            value = manifest("dub")
            value["document"]["source"] = invalid
            with self.subTest(field="source", invalid=invalid):
                self.assert_refused(value)
            value = manifest("dub")
            value["document"]["segments"][0]["reference"] = invalid
            with self.subTest(field="segment reference", invalid=invalid):
                self.assert_refused(value)

    def test_out_of_range_integers_are_refused_without_float_overflow(self):
        for kind, field in (("audiobook", "speed"), ("dub", "duration")):
            with self.subTest(field=field):
                value = manifest(kind)
                value["document"][field] = 10 ** 400
                self.assert_refused(value)

    def test_valid_documents_remain_unchanged(self):
        for kind in ("audiobook", "stories", "dub"):
            value = manifest(kind)
            self.assertEqual(validate_manifest(copy.deepcopy(value)), value)

    def test_malformed_archive_is_refused_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            value = manifest()
            value["voices"][0]["reference"] = []
            source = root / "invalid.vsproject"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("manifest.json", json.dumps(value))
            with self.assertRaises(ArchiveError) as caught:
                read_bundle(source, root / "imported")
            self.assertEqual(caught.exception.status, 400)
            self.assertFalse((root / "imported").exists())

    def test_existing_shared_fixtures_roundtrip(self):
        fixtures = Path(__file__).resolve().parents[1] / "mobile/contract/project-fixtures"
        for name in ("desktop-book.vsproject", "desktop-dub.vsproject"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                original, files = read_bundle(fixtures / name, root / "original")
                write_bundle(original, files, root / "copy.vsproject")
                restored, copied = read_bundle(root / "copy.vsproject", root / "copy")
                self.assertEqual(restored, original)
                self.assertEqual(set(copied), set(files))
                for key in files:
                    self.assertEqual(files[key].read_bytes(), copied[key].read_bytes())


if __name__ == "__main__":
    unittest.main()
