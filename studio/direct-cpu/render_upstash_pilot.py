"""Optional Render start target. Generation is disabled without explicit activation."""
import os
import re
import time

from serve_static import Handler, LIVE, Server
from upstash_relay import make_relay
from outbound_pilot import make_poll_server
from editor_ui.preview import page as qa_editor_page
from editor_ui.invite import Invite, Invites, HOST
from editor_ui.box_setup import BoxSetup
from editor_ui.box_seal import Seal, RestoredBox
from subprocess import TimeoutExpired


class InactiveHandler(Handler):
    def unavailable(self):
        if not self.host_ok():
            return self.info(404, error="Bulunamadı.")
        return self.info(503, service="forge-upstash-relay", active=False)

    do_POST = do_OPTIONS = unavailable

    def do_GET(self):
        if qa_editor_page(self):
            return
        if not self.host_ok() or self.path != "/health":
            return self.info(404, error="Bulunamadı.")
        return self.info(200, service="forge-upstash-relay", active=False)


def make_app(address, host, env):
    if env.get("FORGE_ACTIVATE_PILOT") == "1":
        try:
            mode = env.get("FORGE_PILOT_MODE")
            client = env.get("FORGE_RELAY_CLIENT_TOKEN","")
            worker = env.get("FORGE_WORKER_TOKEN","")
            if mode == "outbound":
                worker = env.get("FORGE_STUDIO_TEST_WORKER") or env.get("FORGE_OUTBOUND_WORKER_TOKEN") or worker
            consent = None
            canary = None
            qa_tokens = env.get("FORGE_STUDIO_QA_INVITES")
            canary_tokens = env.get("FORGE_STUDIO_CANARY_INVITES")
            if qa_tokens or canary_tokens:
                if host != HOST or mode != "outbound":
                    raise ValueError("Pilot invites require the isolated outbound QA host.")
                tokens = [token for group in (qa_tokens, canary_tokens) if group for token in group.split(",")]
                if len(set(tokens)) != len(tokens) or client in tokens or worker in tokens:
                    raise ValueError("Pilot credentials must be independent.")
                expiry = env.get("FORGE_STUDIO_PILOT_EXPIRES", "")
                if qa_tokens and int(expiry) > time.time():
                    consent = Invites(qa_tokens, expiry)
                if canary_tokens and int(expiry) > time.time():
                    canary = Invites(canary_tokens, expiry)
            elif env.get("FORGE_STUDIO_INVITE"):
                if (host != HOST or mode not in ("cold","outbound")
                        or env["FORGE_STUDIO_INVITE"] in (client,worker)):
                    raise ValueError("Studio invitation only supported on isolated QA host.")
                consent = Invite(env["FORGE_STUDIO_INVITE"], env.get("FORGE_STUDIO_INVITE_EXPIRES", ""))
            if mode == "outbound":
                app = make_poll_server(address,host,client,worker)
                app.studio_invite = consent
                app.studio_canary = canary
                return app
            setup = None
            private=env.get("FORGE_BOX_SEAL_PRIVATE","")
            sealed=env.get("FORGE_BOX_SEALED_TOKEN","")
            if sealed:
                if env.get("FORGE_BOX_SETUP_TICKET"):
                    raise ValueError("Staged ingress must be disabled on restore.")
                setup = RestoredBox(private,sealed,env.get("FORGE_BOX_SEALED_UNTIL",""))
            elif env.get("FORGE_BOX_SETUP_TICKET"):
                if env["FORGE_BOX_SETUP_TICKET"] in (env.get("FORGE_RELAY_CLIENT_TOKEN"), env.get("FORGE_STUDIO_INVITE"), env.get("FORGE_WORKER_TOKEN")):
                    raise ValueError("Setup authorization must be independent.")
                setup = BoxSetup(env["FORGE_BOX_SETUP_TICKET"], env.get("FORGE_BOX_SETUP_EXPIRES", ""),
                                 sealer=Seal(private) if private else None)
            app = make_relay(address, {host}, LIVE, env.get("FORGE_RELAY_CLIENT_TOKEN", ""),
                              env.get("FORGE_WORKER_TOKEN", ""), env.get("FORGE_UPSTASH_BASIC_PAIR", ""),
                              env.get("FORGE_UPSTASH_HOST", ""),
                              cold=env.get("FORGE_PILOT_MODE") == "cold", setup=setup)
            app.studio_invite = consent
            app.studio_main_enabled = bool(consent and env.get("FORGE_STUDIO_MAIN_REWRITE")=="1")
            return app
        except (ValueError,OSError,TimeoutExpired):
            # No public detail, token, or upstream attempt when misconfigured.
            pass
    app = Server(address, None, b"", "", {host}, 0)
    app.RequestHandlerClass = InactiveHandler
    return app


if __name__ == "__main__":
    host = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,61}\.onrender\.com", host):
        raise SystemExit("Expected the exact Render service hostname.")
    with make_app(("0.0.0.0", int(os.environ["PORT"])), host, os.environ) as app:
        app.serve_forever()
