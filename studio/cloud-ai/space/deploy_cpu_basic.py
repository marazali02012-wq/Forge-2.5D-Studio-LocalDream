"""Deploy the existing inference package on Hugging Face CPU Basic only."""
import hashlib
import hmac
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.utils import HfHubHTTPError, RepositoryNotFoundError

API = HfApi(endpoint="https://huggingface.co", token=os.environ["HF_TOKEN"])
ROOT = Path(__file__).resolve().parents[1]
SPACE_NAME = "forge-r70-animated-cpu"
MARKER = "Forge-2.5D-Studio-LocalDream/studio/cloud-ai/space (cpu-basic)\n"


def deploy():
    identity = API.whoami()
    owner = identity["name"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", owner):
        raise RuntimeError("Unexpected HF account name")
    role = ((identity.get("auth") or {}).get("accessToken") or {}).get("role")
    spaces = [item.id for item in API.list_spaces(author=owner) if item.id.split("/")[-1].lower().startswith("forge")]
    print("HF identity verified; token role:", role, "Forge Spaces:", spaces, flush=True)
    if role == "read":
        raise RuntimeError("HF access is read-only; a write grant on the Forge Space is required")
    repo = f"{owner}/{SPACE_NAME}"
    access = os.environ["FORGE_ACCESS_TOKEN"]
    if len(access) < 32:
        raise RuntimeError("Forge operator secret unavailable")
    # This credential is scoped to the inference origin. It never grants access to the Worker.
    service_key = hmac.new(access.encode(), b"forge/inference/cpu-basic/v1", hashlib.sha256).hexdigest()
    try:
        info = API.space_info(repo)
    except RepositoryNotFoundError as error:
        if error.response.status_code != 404:
            raise
        API.create_repo(repo, repo_type="space", space_sdk="docker", space_hardware="cpu-basic", private=False)
    else:
        marker = hf_hub_download(repo, "FORGE_SOURCE.txt", repo_type="space", revision=info.sha, token=os.environ["HF_TOKEN"])
        if Path(marker).read_text() != MARKER:
            raise RuntimeError("This existing Space was not deployed from the Forge CPU package")
    runtime = API.get_space_runtime(repo)
    for hardware in (runtime.hardware, runtime.requested_hardware):
        if hardware is not None and hardware != "cpu-basic":
            raise RuntimeError("Existing hardware is outside CPU Basic; no change made")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(ROOT / "prepare_space.py"), tmp], check=True)
        Path(tmp, "FORGE_SOURCE.txt").write_text(MARKER)
        API.add_space_secret(repo, key="FORGE_API_TOKEN", value=service_key)
        API.add_space_variable(repo, key="FORGE_ALLOWED_ORIGINS", value="https://forge-f01-proxy.forge-8ebdafe353b8.workers.dev")
        commit = API.upload_folder(repo_id=repo, repo_type="space", folder_path=tmp, commit_message="Deploy Forge CPU inference " + os.environ["GITHUB_SHA"][:12])
    print("CPU Basic source:", commit.commit_url)
    print("HF inference origin: https://" + owner.lower() + "-" + SPACE_NAME + ".hf.space", flush=True)


if __name__ == "__main__":
    try:
        deploy()
    except HfHubHTTPError as error:
        status = error.response.status_code if error.response is not None else None
        # API errors may include URLs or authentication context. Only report the operation and status.
        route = error.request.url.split("?")[0].split("huggingface.co/")[-1] if error.request else ""
        raise SystemExit(f"Hugging Face refused {route} (HTTP {status}). No plan or hardware upgrade requested.") from None
