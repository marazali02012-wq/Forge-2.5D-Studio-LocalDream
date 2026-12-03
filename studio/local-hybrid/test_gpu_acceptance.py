"""The acceptance gate must not confuse visibility, fallback and real CUDA."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import venv


class AcceptanceTest(unittest.TestCase):
    def test_cpu_output_cannot_pass_cuda_lane(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"auto","selected":"cpu","first_selected":"cpu","actual_production":True}
        worker={"device":"cpu","real_generation":True,"vertices":12,"faces":10}
        with self.assertRaises(ValueError):
            checked_backend(manager,worker,wanted="cuda")

    def test_cuda_lane_requires_matching_worker_and_no_fallback(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"cuda","selected":"cuda:0","first_selected":"cuda:0","actual_production":True,"fallback_reason":None}
        worker={"device":"cuda:0","real_generation":True,"vertices":12,"faces":10}
        self.assertEqual(checked_backend(manager,worker,wanted="cuda"),"cuda:0")
        for candidate in (worker|{"device":"cpu"},worker|{"real_generation":False},worker|{"faces":0}):
            with self.assertRaises(ValueError):
                checked_backend(manager,candidate,wanted="cuda")

    def test_hidden_device_cpu_lane_requires_unavailable_gpu(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"auto","selected":"cpu","first_selected":"cpu","actual_production":True,
                 "fallback_reason":None,"gpu_probe":{"backend":"cuda","devices":[]}}
        worker={"device":"cpu","real_generation":True,"vertices":12,"faces":10}
        self.assertEqual(checked_backend(manager,worker,wanted="cpu-hidden"),"cpu")
        manager["gpu_probe"]["devices"]=[{"index":0,"usable":True}]
        with self.assertRaises(ValueError):
            checked_backend(manager,worker,wanted="cpu-hidden")

    def test_reads_selected_interpreter_installed_metadata(self):
        from gpu_acceptance import GPU_ENCODER_VERSIONS, gpu_encoder_versions
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            venv.EnvBuilder(with_pip=False).create(root)
            python = root / "bin" / "python"
            self.assertEqual(gpu_encoder_versions(python), dict.fromkeys(GPU_ENCODER_VERSIONS))
            site = next(root.glob("lib/python*/site-packages"))
            for name, version in GPU_ENCODER_VERSIONS.items():
                dist = site / f"{name.replace('-', '_')}-{version}.dist-info"
                dist.mkdir()
                (dist / "METADATA").write_text(f"Name: {name}\nVersion: {version}\n")
            self.assertEqual(gpu_encoder_versions(python), GPU_ENCODER_VERSIONS)

    def test_wrong_viT_stack_stops_before_production(self):
        import gpu_acceptance as app
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manager.py").touch()
            (root / "runtime.json").touch()
            (root / "in.png").write_bytes(b"fixture")
            out = root / "output"
            cli = ["gpu_acceptance.py", "--runtime", str(root), "--gpu-python", sys.executable,
                   "--image", str(root / "in.png"), "--output", str(out)]
            usable = {"backend": "cuda", "devices": [{"index": 0, "usable": True}]}
            for installed in (app.GPU_ENCODER_VERSIONS | {"transformers": "5.0.0"}, None):
                stdout = StringIO()
                with patch.object(sys, "argv", cli), patch.object(app, "inspect_gpu", return_value=usable), \
                     patch.object(app, "gpu_encoder_versions", return_value=installed), \
                     patch.object(app.subprocess, "run") as worker, redirect_stdout(stdout):
                    self.assertEqual(app.main(), 1)
                    worker.assert_not_called()
                report = json.loads(stdout.getvalue())
                self.assertEqual(report["stage"], "cuda-encoder-preflight")
                self.assertEqual(report["installed"], installed)
                self.assertFalse(report["gpu_model_generation"])
                self.assertFalse(out.exists())
