import io
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError
from contextlib import redirect_stdout
from outbound_worker import run_worker


class WorkerServiceTests(TestCase):
    def test_service_reconnects_without_reposting_and_accepts_next_job(self):
        job=('a'*32)
        raw=(200,job,'image/png',b'photo')
        with patch('outbound_worker.request',side_effect=[
                 (204,'',None,b''),raw,URLError('lost response'),raw,(204,'',None,b''),(401,'',None,b'')]) as send,              patch('outbound_worker.time.sleep'),patch('outbound_worker.run_job',return_value=b'GLB') as run,              redirect_stdout(io.StringIO()) as output:
            self.assertEqual(run_worker('only.onrender.com','b'*64,Path('/tmp'),service=True),78)
            self.assertIn('RESULT_UNCONFIRMED',output.getvalue())
            self.assertEqual(run.call_count,2)
            self.assertEqual([c.args[2] for c in send.call_args_list],[
                '/v1/worker/claim','/v1/worker/claim','/v1/worker/result/'+job,
                '/v1/worker/claim','/v1/worker/result/'+job,'/v1/worker/claim'])

    def test_interactive_pilot_still_exits_after_one_job(self):
        with patch('outbound_worker.request',side_effect=[
                  (200,'a'*32,'image/png',b'photo'),(204,'',None,b'')]) as send,              patch('outbound_worker.run_job',return_value=b'GLB'),redirect_stdout(io.StringIO()):
            self.assertEqual(run_worker('only.onrender.com','b'*64,Path('/tmp'),service=False),0)
            self.assertEqual(send.call_count,2)
