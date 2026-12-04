import hashlib
import tempfile
import tomllib
import unittest
from pathlib import Path

from prepare_pilot import prepare, SAFE, FILES


class PilotPreparation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.dest, self.source = root / "build", root / "source"
        self.source.mkdir()
        real = Path(__file__).resolve().parent
        self.original = (real / "wrangler.toml.example").read_text()
        self.config = self.source / "wrangler.toml.example"
        self.config.write_text(self.original)
        for name in FILES:
            (self.source / name).write_bytes((real / name).read_bytes())

    def test_closed_deterministic_bundle(self):
        self.config.write_text(self.original + "\n# do-not-copy-test-comment\n")
        (self.source / ".dev.vars").write_text("NEVER_COPY=1")
        r = prepare(self.source, self.dest)
        actual = tomllib.loads((self.dest / "wrangler.toml").read_text())
        actual.pop("compatibility_date")
        self.assertEqual(actual, SAFE)
        self.assertNotIn("do-not-copy", (self.dest / "wrangler.toml").read_text())
        self.assertEqual(set(p.name for p in self.dest.iterdir()),
                         {*FILES, "wrangler.toml", "pilot-manifest.json"})
        for name, sha in r["sha256"].items():
            self.assertEqual(sha, hashlib.sha256((self.dest / name).read_bytes()).hexdigest())
        self.assertEqual(r, prepare(self.source, self.dest.with_name("second")))

    def test_refuses_live_target_or_external_surfaces(self):
        edits = [
            self.original.replace("forge-dot-bridge-lab", "forge-live"),
            self.original.replace("workers_dev = false", "workers_dev = true"),
            self.original.replace("workers_dev = false", "workers_dev = 0"),
            self.original.replace("preview_urls = false", "preview_urls = true"),
            'routes = ["site.example/*"]\n' + self.original,
            'account_id = "unexpected"\n' + self.original,
            self.original + '\n[vars]\nEDITOR_TOKEN = "should-not-copy"\n',
            self.original.replace('class_name = "ForgePrivateQueue"',
                                  'class_name = "ForgePrivateQueue"\nscript_name = "another-worker"'),
        ]
        for config in edits:
            with self.subTest(config=config):
                self.config.write_text(config)
                with self.assertRaises(ValueError):
                    prepare(self.source, self.dest)
                self.assertFalse(self.dest.exists())

    def test_existing_destination_not_touched(self):
        self.dest.mkdir()
        keep = self.dest / "wrangler.toml"
        keep.write_text("preserve")
        with self.assertRaises(FileExistsError):
            prepare(self.source, self.dest)
        self.assertEqual(keep.read_text(), "preserve")


if __name__ == "__main__":
    unittest.main()
