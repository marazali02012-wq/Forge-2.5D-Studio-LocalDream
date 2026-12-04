from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from dot_worker import serve_continuously

class StopLoop(BaseException):
    pass

class ContinuousWorkerTest(unittest.TestCase):
    def run_loop(self, steps):
        seconds=[]
        with patch("dot_worker.one",side_effect=steps):
            with self.assertRaises(StopLoop):
                serve_continuously(object(),Path("."),None,seconds.append)
        return seconds

    def test_idle_and_retry_backoff_reset(self):
        self.assertEqual(self.run_loop([OSError(),OSError(),None,OSError(),StopLoop()]),[2,4,3,2])

    def test_wrong_deployment_does_not_endlessly_poll(self):
        for code in (401,403,404,426):
            with self.subTest(code=code), patch("dot_worker.one",side_effect=HTTPError("https://example.invalid",code,"test",None,None)):
                with self.assertRaises(HTTPError):
                    serve_continuously(object(),Path("."),None,lambda _:self.fail("improper retry"))
