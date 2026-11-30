"""Verified model cache (forge_models.py): pinned weights, SHA-256, atomic writes, offline parts.

Sol moved SAM2.1 tiny to a DNS-blocked machine as seven parts through one-day GitHub artifacts;
that worked once but is not repeatable. The cache makes it repeatable: a manifest pins each file's
SHA-256, a file is used only after it verifies, a download that does not verify never lands in the
cache, and the same check applies to a file assembled from parts.
"""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
import forge_models  # noqa: E402


class Cache(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.payload = os.urandom(300_000)
        self.source = root / "upstream.bin"
        self.source.write_bytes(self.payload)
        self.cache = root / "cache"
        self.entry = {"file": "weights.bin", "sha256": hashlib.sha256(self.payload).hexdigest(),
                      "bytes": len(self.payload), "urls": [self.source.as_uri()], "license": "test"}

    def tearDown(self):
        self.temp.cleanup()

    def test_download_is_verified_and_then_reused_without_network(self):
        path = forge_models.ensure(self.entry, self.cache)
        self.assertEqual(path.read_bytes(), self.payload)
        self.source.unlink()                                  # "offline": the cached copy is enough
        self.assertEqual(forge_models.ensure(self.entry, self.cache), path)

    def test_wrong_bytes_never_land_in_the_cache(self):
        bad = dict(self.entry, sha256="0" * 64)
        with self.assertRaises(forge_models.IntegrityError):
            forge_models.ensure(bad, self.cache)
        self.assertEqual([p.name for p in self.cache.glob("*") if not p.name.startswith(".")], [])

    def test_tampered_cached_file_is_refused(self):
        path = forge_models.ensure(self.entry, self.cache)
        path.write_bytes(self.payload[:-1] + b"x")
        os.utime(path, (1, 1))                                # the stamp no longer matches either
        with self.assertRaises(forge_models.IntegrityError):
            forge_models.ensure(dict(self.entry, urls=[]), self.cache)

    def test_second_source_is_used_when_the_first_fails(self):
        entry = dict(self.entry, urls=[(Path(self.temp.name) / "missing.bin").as_uri(), self.source.as_uri()])
        self.assertEqual(forge_models.ensure(entry, self.cache).read_bytes(), self.payload)

    def test_offline_parts_are_assembled_and_verified(self):
        parts = Path(self.temp.name) / "parts"
        parts.mkdir()
        for i in range(0, len(self.payload), 100_000):
            (parts / f"sam2-part-{i // 100_000:02d}").write_bytes(self.payload[i:i + 100_000])
        path = forge_models.ensure(dict(self.entry, urls=[]), self.cache, parts=parts)
        self.assertEqual(path.read_bytes(), self.payload)
        (parts / "sam2-part-01").write_bytes(b"corrupt")
        with self.assertRaises(forge_models.IntegrityError):
            forge_models.ensure(dict(self.entry, urls=[]), Path(self.temp.name) / "other", parts=parts)

    def test_manifest_pins_the_production_weights(self):
        sam2 = forge_models.MANIFEST["sam2.1_hiera_tiny"]
        self.assertEqual(sam2["sha256"], "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69")
        self.assertTrue(all(url.startswith("https://") for url in sam2["urls"]))
        self.assertEqual(sam2["license"], "Apache-2.0")


if __name__ == "__main__":
    unittest.main()
