import io
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from outbound_worker import NoRedirect, request


class OutboundTransportTests(TestCase):
    def test_no_redirect_follows_exact_authenticated_destination_only(self):
        host='forge-test.onrender.com'
        with patch('outbound_worker.build_opener') as op:
            op.return_value.open.side_effect=HTTPError(
                'https://'+host+'/v1/worker/claim', 302, 'redirect',
                {'Location':'https://else.invalid/'}, io.BytesIO(b''))
            self.assertEqual(request(host,'a'*64,'/v1/worker/claim')[0],302)
            handler=op.call_args.args[0]
            self.assertIsInstance(handler,NoRedirect)
            self.assertIsNone(handler.redirect_request(None,None,302,'redirect',{},'https://else.invalid/'))
            req=op.return_value.open.call_args.args[0]
            self.assertEqual(req.get_method(),'POST')
            self.assertEqual(req.full_url,'https://'+host+'/v1/worker/claim')
            op.return_value.open.assert_called_once()
