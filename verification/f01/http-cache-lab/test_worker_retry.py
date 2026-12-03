"""Exercise retry boundaries without requiring model weights (real HTTP coverage is separate)."""
import importlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.environ["FORGE_TEST_API_DIR"])
os.environ["FORGE_API_TOKEN"] = "local-test-not-a-production-token-0000"
api = importlib.import_module("private_api")


class ScriptedWorker:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.calls = []

    def generate(self, output, sample, resolution, relax, *, timeout):
        self.calls.append((output.exists(), sample.read_bytes(), resolution, relax, timeout))
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            output.mkdir(exist_ok=True)
            (output / "old").write_text("incomplete")
            raise outcome
        return outcome


class RetryContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        (self.path / "input.png").write_bytes(b"same request")

    def execute(self, worker, retry=True, timeout=300):
        with patch.object(api, "MESH_WORKER", worker):
            return api.generate_mesh(self.path, 128, True, retry, timeout=timeout)

    def test_success_is_not_repeated(self):
        worker = ScriptedWorker([{"ok": True}])
        self.assertEqual(self.execute(worker), {"ok": True})
        self.assertEqual(len(worker.calls), 1)

    def test_retry_uses_same_input_and_less_time_but_not_partial_output(self):
        worker = ScriptedWorker([api.WorkerStopped(), {"ok": True}])
        with patch.object(api.time, "monotonic", side_effect=[1, 5]):
            self.assertEqual(self.execute(worker, timeout=9), {"ok": True})
        self.assertEqual(worker.calls, [(False, b"same request", 128, True, 9),
                                        (False, b"same request", 128, True, 5)])

    def test_second_worker_stop_propagates_and_attempts_are_capped(self):
        worker = ScriptedWorker([api.WorkerStopped(), api.WorkerStopped()])
        with self.assertRaises(api.WorkerStopped):
            self.execute(worker)
        self.assertEqual(len(worker.calls), 2)

    def test_timeout_or_model_error_never_retries(self):
        for error in (TimeoutError(), RuntimeError("mesh inference failed"), ValueError()):
            with self.subTest(error=type(error)):
                worker = ScriptedWorker([error])
                with self.assertRaises(type(error)):
                    self.execute(worker)
                self.assertEqual(len(worker.calls), 1)

    def test_exhausted_budget_never_retries(self):
        worker = ScriptedWorker([api.WorkerStopped()])
        with patch.object(api.time, "monotonic", side_effect=[1, 12]):
            with self.assertRaises(TimeoutError):
                self.execute(worker, timeout=9)
        self.assertEqual(len(worker.calls), 1)

    def test_default_disabled_never_retries(self):
        worker = ScriptedWorker([api.WorkerStopped()])
        with self.assertRaises(api.WorkerStopped):
            self.execute(worker, retry=False)
        self.assertEqual(len(worker.calls), 1)
