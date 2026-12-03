"""Asset preparation must never expose an incomplete or unverified final file."""
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


class PrepareAssetsTest(unittest.TestCase):
    def test_short_payload_is_not_published_and_can_be_retried(self):
        from prepare_assets import publish_asset
        with TemporaryDirectory() as t:
            dst=Path(t)/"weight.bin";good=b"known good"
            with self.assertRaises(ValueError):
                publish_asset(dst, sha256(good).hexdigest(),len(good), io.BytesIO(good[:-1]))
            self.assertEqual(list(Path(t).iterdir()),[])
            publish_asset(dst,sha256(good).hexdigest(),len(good),io.BytesIO(good))
            self.assertEqual(dst.read_bytes(),good)

    def test_wrong_hash_leaves_no_file_and_existing_is_not_replaced(self):
        from prepare_assets import publish_asset
        with TemporaryDirectory() as t:
            dst=Path(t)/"file";good=b"real";digest=sha256(good).hexdigest()
            with self.assertRaises(ValueError):
                publish_asset(dst,digest,4,io.BytesIO(b"fake"))
            self.assertFalse(dst.exists())
            dst.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                publish_asset(dst,digest,4,io.BytesIO(good))
            self.assertEqual(dst.read_bytes(),b"keep")
            self.assertEqual(list(Path(t).iterdir()),[dst])

    def test_verify_only_never_creates_destination(self):
        from prepare_assets import prepare
        with TemporaryDirectory() as t:
            root=Path(t)/"absent"
            with self.assertRaises(ValueError):prepare(root,None,False)
            self.assertFalse(root.exists())
