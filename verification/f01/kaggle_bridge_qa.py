"""Exercise Forge's actual HTTP handler against an isolated provider double."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
os.environ["FORGE_API_TOKEN"] = "forge-local-test-access-not-a-real-key"
os.environ["FORGE_ALLOWED_ORIGINS"] = "null"
from kaggle_provider import Kaggle, ProviderError
from private_api_kaggle import BoundedServer, Jobs, KaggleHandler, MAX_WAIT, ORIGINS, TOKEN


class TestProvider:
    def __init__(self, model=b"test model"):
        self.model = model
        self.submissions = 0
        self.uploads = 0
        self.remote = "queued"
        self.admitted = True
        self.lost_submission_response = False

    def admission(self):
        return self.admitted

    def create_dataset(self, slug, raw, suffix):
        assert slug.startswith("forge-f01-input-") and raw and suffix == "png"
        self.uploads += 1

    def dataset_ready(self, slug):
        return True

    def notebook_exists(self, slug, dataset):
        return self.submissions > 0

    def submit(self, slug, dataset, job, digest):
        assert slug.startswith("forge-f01-job-") and job == digest
        self.submissions += 1
        if self.lost_submission_response:
            raise ProviderError()

    def status(self, slug):
        return self.remote

    def output(self, slug, job, digest):
        return self.model, {}


def image():
    buffer = io.BytesIO()
    picture = Image.new("RGB", (128, 128), "white")
    picture.paste(Image.new("RGB", (64, 64), "navy"), (32, 32))
    picture.save(buffer, format="PNG")
    return buffer.getvalue()


def server_for(jobs):
    handler = type("TestHandler", (KaggleHandler,), {"jobs": jobs})
    return BoundedServer(("127.0.0.1", 0), handler)


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.provider = TestProvider()
        self.jobs = Jobs(Path(self.directory.name), self.provider, lambda model, _: model)
        self.server = server_for(self.jobs)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.directory.cleanup()

    def request(self, method="POST", path="/v1/kaggle-jobs", raw=None, token=TOKEN, origin="null", media="image/png"):
        headers = {"Authorization": "Bearer " + token, "Content-Type": media, "Origin": origin}
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, raw, headers)
            response = connection.getresponse()
            result = response.read()
            if response.getheader("Content-Type") == "application/json":
                result = json.loads(result)
            return response.status, result
        finally:
            connection.close()

    def test_concurrent_retries_timeout_recovery_and_output(self):
        raw = image()
        with ThreadPoolExecutor(4) as pool:
            responses = list(pool.map(lambda _: self.request(raw=raw), range(4)))
        self.assertTrue(all(status == 202 for status, _ in responses))
        job = hashlib.sha256(raw).hexdigest()
        self.assertEqual({body["id"] for _, body in responses}, {job})
        path = "/v1/kaggle-jobs/" + job
        self.assertEqual(self.jobs.add(b"different", "png"), None)

        self.provider.admitted = False
        self.jobs.tick()
        self.assertEqual(self.provider.uploads, 0)
        self.provider.admitted = True
        self.provider.lost_submission_response = True
        self.jobs.tick()
        self.jobs.tick()
        self.assertEqual(self.request("GET", path)[1]["status"], "submitting")

        restarted = Jobs(Path(self.directory.name), self.provider, lambda model, _: model)
        restarted.tick()
        restarted.tick()
        self.assertEqual(self.request("GET", path)[1]["status"], "queued")
        with self.jobs.connect() as db:
            db.execute("UPDATE jobs SET created = ?", (time.time() - MAX_WAIT - 1,))
        self.assertEqual(self.request("GET", path)[1]["status"], "timed_out")
        self.assertIsNone(self.jobs.add(b"another", "png"))
        self.assertEqual(self.request(raw=raw)[1]["id"], job)
        self.assertEqual(self.request("GET", path + "/model")[0], 404)

        self.provider.remote = "running"
        restarted.tick()
        self.assertEqual(restarted.get(job)["state"], "running")
        self.provider.remote = "complete"
        restarted.tick()
        restarted.tick()
        self.assertEqual(self.request("GET", path)[1]["status"], "ready")
        self.assertEqual(self.request("GET", path + "/model"), (200, b"test model"))
        self.assertEqual((self.provider.uploads, self.provider.submissions), (1, 1))

    def test_invalid_upload_access_and_remote_failure(self):
        self.assertEqual(self.request(raw=image(), token="bad")[0], 401)
        self.assertEqual(self.request(raw=image(), origin="https://other.invalid")[0], 403)
        self.assertEqual(self.request(raw=b"not a PNG")[0], 400)
        job = self.request(raw=image())[1]["id"]
        for _ in range(4):
            self.jobs.tick()
        self.provider.remote = "error"
        self.jobs.tick()
        path = "/v1/kaggle-jobs/" + job
        self.assertEqual(self.request("GET", path)[1]["status"], "error")
        self.assertEqual(self.request("GET", path + "/model")[0], 404)
        self.assertEqual(self.request(raw=image())[1]["id"], job)
        self.assertEqual(self.provider.submissions, 1)

    def test_intake_reasons_reach_the_editor(self):
        # F01.01: specific Turkish reasons from forge_image, no job for a rejected file.
        tiny = io.BytesIO()
        Image.new("RGB", (20, 20), "red").save(tiny, format="PNG")
        photo = io.BytesIO()
        Image.frombytes("RGB", (256, 256), bytes(range(256)) * 768).save(photo, format="JPEG", quality=90)
        for raw, media, code in ((tiny.getvalue(), "image/png", "too_small"),
                                 (photo.getvalue()[:3000], "image/jpeg", "corrupt"),
                                 (image(), "image/jpeg", "type_mismatch")):
            with self.subTest(code=code):
                status, body = self.request(raw=raw, media=media)
                self.assertEqual(status, 400)
                self.assertEqual(body["code"], code)
                self.assertTrue(body["error"])
        self.assertEqual(self.provider.submissions, 0)
        cutout = io.BytesIO()
        rgba = Image.new("RGBA", (128, 128), (255, 0, 0, 0))
        rgba.paste(Image.new("RGBA", (64, 64), (20, 90, 200, 255)), (32, 32))
        rgba.save(cutout, format="PNG")
        self.assertEqual(self.request(raw=cutout.getvalue())[0], 202)

    def test_admission_requires_confirmed_free_scaling_and_terminal_job(self):
        provider = Kaggle("fixture", "KGAT_fixture", "existing")
        baseline = {"totalTimeAllowed": "108000s", "timeUsed": "4200s", "timeReserved": "0s"}
        def simulate(state, quota):
            def rpc(service, method, payload):
                if method == "GetKernelSessionStatus":
                    return {"status": state}
                if method == "GetAcceleratorQuotaStatistics":
                    return {"gpuQuota": quota}
                self.fail("Unexpected write or RPC")
            provider.rpc = rpc
        for value in (True, None, 0, "false"):
            with self.subTest(paid=value):
                simulate("COMPLETE", {**baseline, "isPayToScaleEnabled": value})
                self.assertFalse(provider.admission())
        # Live 2026-11-28 reply shape omits the flag. Absent means UNKNOWN: no
        # GPU allocation without an explicit false or a fresh human attestation.
        simulate("COMPLETE", baseline)
        self.assertFalse(provider.admission())
        import datetime
        today = datetime.date.today()
        for attestation, expected in (
            (f"no-paid-scaling:{today.isoformat()}", True),
            (f"no-paid-scaling:{(today - datetime.timedelta(days=30)).isoformat()}", True),
            (f"no-paid-scaling:{(today - datetime.timedelta(days=31)).isoformat()}", False),
            (f"no-paid-scaling:{(today + datetime.timedelta(days=1)).isoformat()}", False),
            ("no-paid-scaling:2026-13-40", False), ("yes", False), ("", False), (None, False),
        ):
            with self.subTest(attestation=attestation):
                provider.attestation = attestation
                simulate("COMPLETE", baseline)
                self.assertIs(provider.admission(), expected)
        provider.attestation = f"no-paid-scaling:{today.isoformat()}"
        for value in (True, None, 0, "false"):
            with self.subTest(attested_but_paid=value):
                simulate("COMPLETE", {**baseline, "isPayToScaleEnabled": value})
                self.assertFalse(provider.admission())  # attestation never overrides a value
        simulate("COMPLETE", {**baseline, "isPayToScaleEnabled": False})
        self.assertTrue(provider.admission())
        simulate("COMPLETE", {**baseline, "timeUsed": "100801s"})
        self.assertFalse(provider.admission())          # < 2 GPU sessions of free quota left
        simulate("COMPLETE", {"timeUsed": "4200s"})
        self.assertFalse(provider.admission())
        simulate("COMPLETE", None)
        self.assertFalse(provider.admission())
        provider.attestation = None
        for state in ("QUEUED", "RUNNING", "CANCEL_REQUESTED", 0, "UNKNOWN"):
            simulate(state, {**baseline, "isPayToScaleEnabled": False})
            self.assertFalse(provider.admission())
        simulate("COMPLETE", {**baseline, "isPayToScaleEnabled": False})
        self.assertTrue(provider.admission())
        simulate("COMPLETE", {**baseline, "timeUsed": "107000s", "isPayToScaleEnabled": False})
        self.assertFalse(provider.admission())

    def test_kaggle_rpc_status_and_binary_integrity(self):
        provider = Kaggle("fixture", "KGAT_fixture", "existing")
        provider.rpc = lambda *_: {}
        self.assertEqual(provider.status("existing"), "queued")
        self.assertFalse(provider.admission())
        provider.rpc = lambda *_: {"status": "SOMETHING_NEW"}
        self.assertEqual(provider.status("existing"), "unreported")
        provider.rpc = lambda *_: {"status": 0}
        self.assertEqual(provider.status("existing"), "queued")
        provider.rpc = lambda *_: {"status": 3}
        self.assertEqual(provider.status("existing"), "error")
        calls = []
        provider.rpc = lambda *args: calls.append(args)
        provider.submit("test-notebook", "test-dataset", "a" * 64, "b" * 64)
        self.assertEqual(len(calls), 1)
        payload = calls[0][2]
        self.assertTrue(payload["isPrivate"])
        self.assertIn("forge-f01-auto", payload["text"])
        self.assertNotIn(provider.token, payload["text"])

        provider.rpc = lambda *_: {"files": [
            {"fileName": "report.json", "url": "https://storage.googleapis.com/fixture/report.json"},
            {"fileName": "source.png", "url": "https://storage.googleapis.com/fixture/source.png"},
            {"fileName": "model.glb", "url": "https://storage.googleapis.com/fixture/model.glb"},
        ]}
        output = {"report.json": b"{}", "source.png": image(), "model.glb": b"bad"}
        provider.read = lambda request, *_: output[request.full_url.rsplit("/", 1)[1]]
        with self.assertRaises(ValueError):
            provider.output("test-notebook", "id", "digest")

    def test_engine_mask_travels_with_the_output_and_is_verified(self):
        # F01.04 orientation needs the engine mask; it is checked like every other output.
        provider = Kaggle("fixture", "KGAT_fixture", "existing")
        model = (Path(__file__).resolve().parent / "evidence/models/clock-mobile.glb").read_bytes()
        mask = (Path(__file__).resolve().parent / "evidence/masks/clock.png").read_bytes()
        source = image()
        sha = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731
        report = {"job_id": "id", "actual_inference": True, "original_sha256": "digest", "engine": "TripoSG",
                  "model_revision": "2c1c516d22d58db486a058d98d31bb6177344e06", "source_sha256": sha(source),
                  "glb_sha256": sha(model), "bytes": len(model), "mask_sha256": sha(mask)}
        names = ("report.json", "source.png", "model.glb", "mask.png")
        provider.rpc = lambda *_: {"files": [
            {"fileName": n, "url": f"https://storage.googleapis.com/fixture/{n}"} for n in names]}
        files = {"report.json": json.dumps(report).encode(), "source.png": source, "model.glb": model, "mask.png": mask}
        provider.read = lambda request, *_: files[request.full_url.rsplit("/", 1)[1]]
        _, received = provider.output("test-notebook", "id", "digest")
        self.assertEqual(received["engine_mask_png"], mask)
        self.assertEqual(received["engine_source_png"], source)      # F01.08 colour input
        # The batch tool stores this report: the PNG bytes once crashed json.dumps hours into a run.
        import importlib.util
        spec = importlib.util.spec_from_file_location("kaggle_cpu_batch", Path(__file__).resolve().parent / "kaggle_cpu_batch.py")
        batch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(batch)
        with tempfile.TemporaryDirectory() as temp:
            batch.store_report(Path(temp), dict(received))
            self.assertEqual((Path(temp) / "mask.png").read_bytes(), mask)
            stored = json.loads((Path(temp) / "report.json").read_text())
            self.assertEqual(stored["mask_sha256"], sha(mask))
            self.assertFalse({"engine_mask_png", "engine_source_png"} & set(stored))
            self.assertEqual(sorted(p.name for p in Path(temp).iterdir()), ["mask.png", "report.json"])
        # The session's mobile GLB (F01.10 batch): fetched only when the report vouches for it.
        self.assertIsNone(provider.mobile_output("test-notebook", received))
        received["mobile"] = {"gate_passed": True, "glb_sha256": sha(model), "glb_bytes": len(model)}
        provider.rpc = lambda *_: {"files": [
            {"fileName": n, "url": f"https://storage.googleapis.com/fixture/{n}"} for n in (*names, "mobile.glb")]}
        files["mobile.glb"] = model
        self.assertEqual(provider.mobile_output("test-notebook", received), model)
        files["mobile.glb"] = model[:-1] + b"x"                  # tampered mobile model
        with self.assertRaises(ValueError):
            provider.mobile_output("test-notebook", received)
        files["mobile.glb"] = model
        files["mask.png"] = mask[:-1] + b"x"                     # tampered mask
        with self.assertRaises(ValueError):
            provider.output("test-notebook", "id", "digest")
        del report["mask_sha256"]                                # older session without a mask
        files["report.json"] = json.dumps(report).encode()
        _, received = provider.output("test-notebook", "id", "digest")
        self.assertNotIn("engine_mask_png", received)
        self.assertNotIn("engine_source_png", received)

    def test_legacy_credentials_use_basic_auth_for_the_owner_only(self):
        # The KGAT token is rejected by Kaggle (official CLI also 401, 2026-11-29); the legacy
        # kaggle.json credential (username + key) works, as in the Worker's KAGGLE_JSON.
        import base64
        provider = Kaggle("fixture", "", "existing", accelerator="cpu",
                          legacy={"username": "fixture", "key": "abc123"})
        seen = []
        provider.read = lambda request, *_: seen.append(request.get_header("Authorization")) or b'{"status": 1}'
        provider.rpc("kernels.KernelsApiService", "GetKernelSessionStatus", {})
        self.assertEqual(seen, ["Basic " + base64.b64encode(b"fixture:abc123").decode()])
        for bad in ({"username": "someone-else", "key": "abc123"}, {"username": "fixture", "key": "a b"}, {"username": "fixture"}):
            with self.assertRaises(ValueError):
                Kaggle("fixture", "", "existing", accelerator="cpu", legacy=bad)

    def test_cpu_session_skips_gpu_queue_and_ships_exact_sources(self):
        provider = Kaggle("fixture", "KGAT_fixture", "existing", accelerator="cpu")
        asked = []

        def quota_only(reply):
            def rpc(service, method, payload):
                asked.append(method)
                if method != "GetAcceleratorQuotaStatistics":
                    self.fail("CPU admission must not wait for the GPU notebook or write anything")
                if isinstance(reply, Exception):
                    raise reply
                return reply
            return rpc
        # Live reply shape (flag omitted) and an explicit false admit a CPU session.
        for reply in ({"gpuQuota": {"totalTimeAllowed": "108000s"}},
                      {"gpuQuota": {"isPayToScaleEnabled": False}, "tpuQuota": {}}, {}):
            provider.rpc = quota_only(reply)
            self.assertTrue(provider.admission())
        # Any explicit paid-scaling value but false, for any accelerator, or an
        # unreadable quota stops every new job, CPU included.
        for reply in ({"gpuQuota": {"isPayToScaleEnabled": True}},
                      {"tpuQuota": {"isPayToScaleEnabled": None}},
                      {"gpuQuota": {"isPayToScaleEnabled": "false"}},
                      ProviderError(), "not-a-dict"):
            with self.subTest(cpu_refused=reply):
                provider.rpc = quota_only(reply)
                self.assertFalse(provider.admission())
        self.assertEqual(set(asked), {"GetAcceleratorQuotaStatistics"})
        calls = []
        provider.rpc = lambda *args: calls.append(args)
        provider.submit("test-notebook", "test-dataset", "a" * 64, "a" * 64)
        payload = calls[0][2]
        self.assertFalse(payload["enableGpu"])
        self.assertFalse(payload["enableTpu"])
        self.assertEqual(payload["sessionTimeoutSeconds"], 9 * 3600)   # one live session needed > 4 h
        self.assertIn("timeout=int(8.5 * 3600)", payload["text"])
        self.assertNotIn("machineShape", payload)
        self.assertTrue(payload["isPrivate"])
        self.assertNotIn(provider.token, payload["text"])
        namespace = {}
        exec(payload["text"].split('"""F01 private Kaggle CPU session', 1)[0], namespace)
        root = Path(__file__).resolve().parents[2] / "studio/cloud-ai"
        for name in ("forge_color.py", "forge_image.py", "forge_mask.py", "forge_orient.py", "triposg_cpu.py"):
            self.assertEqual(namespace["FORGE_FILES"][name], (root / name).read_text())
        self.assertIn('forge / "forge_image.py", inputs[0], out / "source.png"', payload["text"])
        # F01.04: the session ships the engine mask and orients the mobile model before delivery.
        self.assertIn('mask_sha256=sha(out / "mask.png")', payload["text"])
        self.assertIn('str(forge / "forge_orient.py"), str(lod_dir / "candidate.glb")', payload["text"])
        # F01.08: the session colours the oriented mobile model with pinned TripoSR source and weights.
        self.assertIn('str(forge / "forge_color.py"), str(out / "mobile.glb")', payload["text"])
        self.assertIn("107cefdc244c39106fa830359024f6a2f1c78871", payload["text"])
        # The session also builds the gated mobile GLB with the permissive LOD.
        lod = Path(__file__).resolve().parent
        for name in ("triposg_openmesh_lod.py", "triposg_permissive_lod.py", "openmvs_mobile_lod.py", "khronos_check.mjs"):
            self.assertEqual(namespace["FORGE_FILES"][name], (lod / name).read_text())
        self.assertIn('report["mobile"] = mobile', payload["text"])
        self.assertIn("nodejs-wheel-binaries==22.12.0", payload["text"])
        self.assertEqual(namespace["FORGE_IMAGE_SHA256"], "a" * 64)
        self.assertIs(namespace["FORGE_BF16"], False)
        # SAM2 refuses imports from its checkout's parent directory (live failure).
        self.assertIn('forge = base / "forge"', payload["text"])
        self.assertIn('sam2_src = base / "sam2"', payload["text"])
        self.assertNotIn('base / "forge_mask.py"', payload["text"])
        provider.rpc = lambda *_: {"metadata": {
            "isPrivate": True, "currentVersionNumber": 1,
            "datasetDataSources": ["fixture/test-dataset"]}}
        self.assertTrue(provider.notebook_exists("test-notebook", "test-dataset"))
        gpu = Kaggle("fixture", "KGAT_fixture", "existing")
        gpu.rpc = provider.rpc
        with self.assertRaises(ValueError):
            gpu.notebook_exists("test-notebook", "test-dataset")
        with self.assertRaises(ValueError):
            Kaggle("fixture", "KGAT_fixture", "existing", accelerator="tpu")

    def test_dataset_creation_uses_official_api_without_cli(self):
        provider = Kaggle("fixture", "KGAT_fixture", "existing")
        calls, uploads = [], []

        def rpc(service, method, body):
            calls.append((method, body))
            if method == "GetDatasetStatus":
                raise ProviderError(403)
            if method == "StartBlobUpload":
                return {"token": "blob-token", "createUrl": (
                    "https://www.googleapis.com/upload/storage/v1/b/kaggle-data-sets/o?uploadType=resumable")}
            return {"ref": "https://www.kaggle.com/datasets/fixture/forge-f01-input-x", "status": "Ok"}
        provider.rpc = rpc
        provider.read = lambda request, *_: uploads.append(request) or b""
        raw = image()
        provider.create_dataset("forge-f01-input-x", raw, "png")
        self.assertEqual([name for name, _ in calls], ["GetDatasetStatus", "StartBlobUpload", "CreateDataset"])
        self.assertEqual(calls[1][1]["contentLength"], len(raw))
        self.assertEqual(calls[1][1]["type"], "DATASET")
        created = calls[2][1]
        self.assertIs(created["isPrivate"], True)
        self.assertEqual(created["files"], [{"token": "blob-token"}])
        self.assertEqual((uploads[0].get_method(), uploads[0].data), ("PUT", raw))
        self.assertEqual(uploads[0].get_header("Content-range"), f"bytes 0-{len(raw) - 1}/{len(raw)}")
        self.assertNotIn("KGAT_fixture", json.dumps(created))
        def missing_then(url):
            def rpc(service, method, body):
                if method == "GetDatasetStatus":
                    raise ProviderError(404)
                if method == "StartBlobUpload":
                    return {"token": "t", "createUrl": url}
                self.fail("No dataset without a verified upload")
            return rpc
        for url in ("http://storage.googleapis.com/x", "https://evil.example/x",
                    "https://user@storage.googleapis.com/x", "https://www.googleapis.com/drive/v3/x"):
            provider.rpc = missing_then(url)
            with self.assertRaises(ValueError):
                provider.create_dataset("forge-f01-input-x", raw, "png")
        # An existing dataset with the fixed slug is reused, never duplicated.
        provider.rpc = lambda s, m, b: {"status": "READY"} if m == "GetDatasetStatus" else self.fail(m)
        provider.create_dataset("forge-f01-input-x", raw, "png")
        # Creation is confirmed only by the CLI's success rule.
        def refused(service, method, body):
            if method == "GetDatasetStatus":
                raise ProviderError(404)
            if method == "StartBlobUpload":
                return {"token": "t", "createUrl": "https://storage.googleapis.com/x"}
            return {"status": "Error", "error": "slug in use"}
        provider.rpc = refused
        with self.assertRaises(ValueError):
            provider.create_dataset("forge-f01-input-x", raw, "png")

    def test_failed_dataset_creation_is_retried_once_per_minute(self):
        class Flaky(TestProvider):
            def __init__(self):
                super().__init__()
                self.created = 0

            def create_dataset(self, slug, raw, suffix):
                self.created += 1
                if self.created == 1:
                    raise ValueError("Unexpected Kaggle upload host")

            def dataset_ready(self, slug):
                if self.created < 2:
                    raise ProviderError(403)
                return True

        provider = Flaky()
        jobs = Jobs(Path(self.directory.name) / "flaky", provider, lambda model, _: model)
        job = jobs.add(image(), "png")
        jobs.tick()
        self.assertEqual((jobs.get(job)["state"], provider.created), ("dataset", 1))
        jobs.tick()
        self.assertEqual(provider.created, 1)  # rate limited
        with jobs.connect() as db:
            db.execute("UPDATE jobs SET changed = changed - 61")
        jobs.tick()
        self.assertEqual(provider.created, 2)
        for _ in range(3):
            jobs.tick()
        self.assertEqual(provider.submissions, 1)
        self.assertEqual(jobs.get(job)["state"], "queued")

    def test_missing_private_notebook_403_is_confirmed_by_listing(self):
        provider = Kaggle("fixture", "KGAT_fixture", "existing", accelerator="cpu")
        listing = {"kernels": [{"ref": "fixture/other"}]}

        def rpc(service, method, body):
            if method == "GetKernel":
                raise ProviderError(403)
            if method == "ListKernels":
                self.assertEqual(body["search"], "forge-f01-job-a")
                return listing
            self.fail(method)
        provider.rpc = rpc
        self.assertFalse(provider.notebook_exists("forge-f01-job-a", "forge-f01-input-a"))
        listing["kernels"].append({"ref": "fixture/forge-f01-job-a"})
        with self.assertRaises(ProviderError):
            provider.notebook_exists("forge-f01-job-a", "forge-f01-input-a")

        def unlisted(service, method, body):
            if method == "GetKernel":
                raise ProviderError(403)
            raise ProviderError(401)
        provider.rpc = unlisted
        with self.assertRaises(ProviderError):
            provider.notebook_exists("forge-f01-job-a", "forge-f01-input-a")

    def test_provider_wait_limit_controls_timeout(self):
        slow = Jobs(Path(self.directory.name) / "slow", TestProvider(), lambda model, _: model,
                    max_wait=6 * 3600)
        job = slow.add(image(), "png")
        with slow.connect() as db:
            db.execute("UPDATE jobs SET created = ?", (time.time() - MAX_WAIT - 1,))
        handler = type("SlowHandler", (KaggleHandler,), {"jobs": slow})
        with BoundedServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                connection.request("GET", "/v1/kaggle-jobs/" + job,
                                   headers={"Authorization": "Bearer " + TOKEN, "Origin": "null"})
                body = json.loads(connection.getresponse().read())
                connection.close()
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(body["status"], "waiting")   # 3 h old, but the provider allows 6 h


def serve_fixture(model):
    provider = TestProvider(Path(model).read_bytes())
    with tempfile.TemporaryDirectory() as directory:
        jobs = Jobs(Path(directory), provider, lambda data, _: data)
        with server_for(jobs) as server:
            ORIGINS.add(f"http://127.0.0.1:{server.server_port}")

            def run():
                while not provider.submissions:
                    jobs.tick()
                    time.sleep(.15)
                for state in ("queued",) * 9 + ("running",) * 7 + ("complete",) * 100:
                    provider.remote = state
                    jobs.tick()
                    time.sleep(.35)
            threading.Thread(target=run, daemon=True).start()
            print(server.server_port, flush=True)
            server.serve_forever()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve-fixture":
        serve_fixture(sys.argv[2])
    else:
        unittest.main()
