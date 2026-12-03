"""Safe recovery behavior in temporary local spools; no geometry fixtures shipped."""
import fcntl
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from local_queue import Queue, work


class WorkerRecovery(unittest.TestCase):
    def test_abandoned_row_is_failed_only_after_fence_released(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            q = Queue(root / "jobs.sqlite3")
            old = q.submit("alice", b"old routing fixture")
            queued = q.submit("bob", b"queued routing fixture")
            self.assertEqual(q.claim()[0], old)
            with q.path.with_suffix(".worker.lock").open("a") as live:
                fcntl.flock(live, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertEqual(work(q, root)["state"], "worker_busy")
                self.assertEqual(q.status("alice", old), "running")
            # A finished orphan leaves its own scratch, not a delivered result.
            scratch = q.path.with_suffix(".work")
            scratch.mkdir()
            (scratch / "partial").write_bytes(b"temp")
            # Missing engine causes only the newly claimed routing fixture to fail.
            self.assertEqual(work(q, root)["id"], queued)
            self.assertEqual(q.result("alice", old), ("failed", None, {"error": "interrupted worker"}))
            self.assertEqual(q.status("bob", queued), "failed")
            self.assertFalse(scratch.exists())
            self.assertIsNone(q.result("bob", old))

    def test_guard_bounds_a_stalled_local_engine(self):
        guard = Path(__file__).with_name("queue_guard.py")
        result = subprocess.run([sys.executable, str(guard), "1", sys.executable,
                                 "-c", "import time; time.sleep(60)"],
                                start_new_session=True, timeout=5)
        self.assertEqual(result.returncode, -signal.SIGKILL)
