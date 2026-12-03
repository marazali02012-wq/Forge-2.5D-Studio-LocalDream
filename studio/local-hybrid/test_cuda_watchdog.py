import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import manager
from runtime import cuda_worker_timeout, CudaWorkerDeadline


class CudaWatchdogTest(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(cuda_worker_timeout("cuda:0"))

    def test_only_configured_cuda_worker_gets_deadline(self):
        with patch.dict(os.environ, {"FORGE_CUDA_TIMEOUT_SECONDS": "90"}):
            self.assertEqual(cuda_worker_timeout("cuda:0"), 90)
            self.assertIsNone(cuda_worker_timeout("cpu"))
        for invalid in ("-1", "3.5", "301", "9999999", ""):
            with patch.dict(os.environ, {"FORGE_CUDA_TIMEOUT_SECONDS": invalid}):
                with self.assertRaises(ValueError):
                    cuda_worker_timeout("cuda:0")
                self.assertIsNone(cuda_worker_timeout("cpu"))

    def test_auto_retries_once_and_discards_partial_output(self):
        with TemporaryDirectory() as t:
            args = SimpleNamespace(device="auto", output=Path(t) / "result")
            calls = []
            def run(a, device, interpreter):
                calls.append(device)
                if device.startswith("cuda:"):
                    a.output.mkdir()
                    (a.output / "partial").touch()
                    raise CudaWorkerDeadline("fixture")
                self.assertFalse(a.output.exists())
            with patch.object(manager, "run", side_effect=run):
                self.assertEqual(manager.run_attempt(args, "cuda:2", "gpu"), ("cpu", "cuda_worker_timeout"))
            self.assertEqual(calls, ["cuda:2", "cpu"])

    def test_strict_cuda_and_unrelated_timeout_do_not_retry(self):
        for mode, error in [("cuda", CudaWorkerDeadline("fixture")), ("auto", TimeoutError("other"))]:
            with patch.object(manager, "run", side_effect=error) as run:
                with self.assertRaises(type(error)):
                    manager.run_attempt(SimpleNamespace(device=mode), "cuda:0", "gpu")
                self.assertEqual(run.call_count, 1)
