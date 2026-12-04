from http.client import HTTPConnection
import importlib.util
import json
import unittest
from test_upstash_relay import running


class RenderPilotTests(unittest.TestCase):
    def test_missing_or_invalid_configuration_stays_inactive(self):
        self.assertIsNotNone(importlib.util.find_spec("render_upstash_pilot"), "Render pilot must fail closed")
        from render_upstash_pilot import make_app
        for env in ({}, {"FORGE_ACTIVATE_PILOT": "1"}, {"FORGE_ACTIVATE_PILOT": "1", "FORGE_WORKER_TOKEN": "invalid"}):
            s = make_app(("127.0.0.1", 0), "127.0.0.1", env)
            with self.subTest(env=env), running(s) as port:
                c=HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    for method,path,status in [("GET","/health",200),("OPTIONS","/v1/generate",503),("POST","/v1/generate",503)]:
                        c.request(method,path,headers={"Host":"127.0.0.1"})
                        r=c.getresponse()
                        self.assertEqual(r.status,status)
                        self.assertIs(json.loads(r.read())['active'],False)
                        self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))
                finally:
                    c.close()

    def test_activation_requires_explicit_flag_and_three_valid_secrets(self):
        self.assertIsNotNone(importlib.util.find_spec("render_upstash_pilot"), "Render pilot must fail closed")
        from render_upstash_pilot import make_app
        env={"FORGE_ACTIVATE_PILOT":"1","FORGE_WORKER_TOKEN":"1"*64,"FORGE_RELAY_CLIENT_TOKEN":"2"*64,
             "FORGE_UPSTASH_BASIC_PAIR":"fixture:fixture","FORGE_UPSTASH_HOST":"fixture-7860.preview.box.upstash.com"}
        with make_app(("127.0.0.1", 0), "127.0.0.1", env) as s:
            self.assertEqual(s.RequestHandlerClass.__name__,"RelayHandler")
            self.assertEqual(s.hosts,{"127.0.0.1"})
