import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

import dot_worker as d

class WorkerTest(unittest.TestCase):
    def test_remote_requires_access_and_local_does_not_accept_it(self):
        with self.assertRaises(ValueError):
            d.Queue("https://staging.example.com", "a"*40)
        with self.assertRaises(ValueError):
            d.Queue("http://127.0.0.1:3333", "a"*40, "id", "secret")
        with self.assertRaises(ValueError):
            d.Queue("http://staging.example.com", "a"*40, "id", "secret")
        q=d.Queue("https://staging.example.com", "a"*40, "id", "secret")
        self.assertEqual(q.access, {"CF-Access-Client-Id":"id", "CF-Access-Client-Secret":"secret"})

    def test_batch_runs_serially_and_stops_after_requested_count(self):
        with TemporaryDirectory() as tmp:
            for name in ("manager.py","runtime.json"):
                (Path(tmp)/name).touch()
            argv=["dot_worker.py","--url","http://127.0.0.1:1","--runtime",tmp,"--max-jobs","3"]
            buf=io.StringIO()
            with patch.object(sys,"argv",argv), patch.dict(os.environ,{"FORGE_BRIDGE_WORKER_TOKEN":"a"*40},clear=True), \
                 patch.object(d,"one",side_effect=[{"status":"done","n":n} for n in range(3)]) as work, redirect_stdout(buf):
                self.assertEqual(d.main(),0)
                self.assertEqual(work.call_count,3)
            self.assertEqual([json.loads(x)["n"] for x in buf.getvalue().splitlines()],[0,1,2])
