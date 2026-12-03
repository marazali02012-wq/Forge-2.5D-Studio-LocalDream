"""Local launcher failures must not start a server or create a runtime."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENTRY = Path(__file__).with_name("launch.py")


class LaunchTest(unittest.TestCase):
    def run_launch(self, *args):
        return subprocess.run([sys.executable, str(ENTRY), *args], capture_output=True,
                              text=True, timeout=8)

    def test_missing_runtime_without_explicit_install(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t) / "runtime"
            result = self.run_launch("--runtime", str(target), "--check-only")
            self.assertEqual(result.returncode, 2)
            self.assertIn("Kurulum yok", result.stderr)
            self.assertFalse(target.exists())
            self.assertNotIn("127.0.0.1", result.stdout)

    def test_refuses_install_over_existing_directory(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t) / "runtime"
            target.mkdir()
            sentinel = target/"keep.txt"
            sentinel.write_text("keep")
            result = self.run_launch("--runtime", str(target), "--assets", t)
            self.assertEqual(result.returncode, 2)
            self.assertIn("üzerine yaz", result.stderr)
            self.assertEqual(sentinel.read_text(), "keep")

    def test_untrusted_runtime_metadata_quits_before_interpreter(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t)
            (target/"runtime.json").write_text('{"engine":"other","python":"/not-used"}')
            result = self.run_launch("--runtime", str(target), "--check-only")
            self.assertEqual(result.returncode, 2)
            self.assertIn("sürümü", result.stderr)
