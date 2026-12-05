from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,mock
from zipfile import ZipFile
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/"release"))
import bundle_static_pilot as release


class BundleTests(TestCase):
    def test_invalid_base_and_existing_folder_refuse(self):
        with TemporaryDirectory() as p:
            dest=Path(p)/"new"
            with self.assertRaises(ValueError):
                release.bundle(b"changed",dest)
            self.assertFalse(dest.exists())
            dest.mkdir()
            with mock.patch.object(release,"PIN",release.digest(b"same")):
                with self.assertRaises(FileExistsError):
                    release.bundle(b"same",dest)

    def test_exact_rollback_and_deterministic_archives(self):
        with TemporaryDirectory() as p:
            base=b"known root"
            def package(data,dest):
                dest.mkdir()
                (dest/"index.html").write_bytes(data)
                (dest/"3d-test").mkdir()
                (dest/"3d-test/index.html").write_bytes(b"pilot")
                return {"pilot_sha256":release.digest(b"pilot")}
            with mock.patch.object(release,"PIN",release.digest(base)),mock.patch.object(release,"package",package):
                a=release.bundle(base,Path(p)/"one")
                b=release.bundle(base,Path(p)/"two")
            self.assertEqual(a,b)
            self.assertFalse(a["safe_to_publish"])
            for mode in ("candidate_zip","rollback_zip"):
                with ZipFile(Path(p)/"one"/a[mode]["name"]) as z:
                    self.assertEqual(z.read("index.html"),base)
                    self.assertEqual(z.namelist(),a[mode]["members"])
                    self.assertIsNone(z.testzip())

    def test_archive_cap_prevents_publish(self):
        with TemporaryDirectory() as p,mock.patch.object(release,"MAX_BYTES",10):
            with self.assertRaises(ValueError):
                release.archive(Path(p)/"too_big.zip",[("index.html",b"body")])
