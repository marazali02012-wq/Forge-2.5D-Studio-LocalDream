"""Local launcher failures must not start a server or create a runtime."""
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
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

    def test_opt_in_cuda_reaches_normal_local_server(self):
        import launch
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            gpu = root / "gpu" / "bin" / "python"
            args = ["launch.py", "--runtime", t, "--gpu-python", str(gpu),
                    "--queue-directory", str(root / "queue")]
            with patch.object(sys, "argv", args), patch.object(launch, "check", return_value={"device": "cpu"}), \
                 patch.object(launch, "gpu_option", return_value=(str(gpu), "cuda-ready")), \
                 patch.object(launch.os, "execv") as execute:
                launch.main()
            server = execute.call_args.args[1]
            self.assertIn("local_link.py", Path(server[1]).name)
            self.assertEqual(server[server.index("--gpu-python") + 1], str(gpu))
            self.assertIn("--queue-directory", server)

    def test_cpu_only_build_does_not_enable_gpu(self):
        import launch, gpu_acceptance, hardware
        with patch.object(gpu_acceptance, "gpu_encoder_versions", return_value=gpu_acceptance.GPU_ENCODER_VERSIONS), \
             patch.object(hardware, "inspect_gpu", return_value={"backend": "cpu", "devices": []}):
            self.assertEqual(launch.gpu_option(Path(sys.executable)), (None, "cuda-build-unavailable"))

    def test_cuda_build_without_visible_device_can_recover_between_jobs(self):
        import launch, gpu_acceptance, hardware
        with patch.object(gpu_acceptance, "gpu_encoder_versions", return_value=gpu_acceptance.GPU_ENCODER_VERSIONS), \
             patch.object(hardware, "inspect_gpu", return_value={"backend": "cuda", "devices": []}):
            self.assertEqual(launch.gpu_option(Path(sys.executable)), (str(Path(sys.executable).absolute()), "cuda-not-visible"))

    def test_wrong_encoder_never_checks_or_enables_cuda(self):
        import launch, gpu_acceptance, hardware
        with patch.object(gpu_acceptance, "gpu_encoder_versions", return_value={}), \
             patch.object(hardware, "inspect_gpu") as probe:
            self.assertEqual(launch.gpu_option(Path(sys.executable)), (None, "encoder-version-mismatch"))
            probe.assert_not_called()
