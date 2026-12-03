"""Build a default-off candidate from the exact pinned Forge API in a disposable copy."""
import argparse
import hashlib
from pathlib import Path

PINNED = {
    "private_api.py": "52c033e9e780fe17c60a13d560d4473dd6f00ede3ee757787ad29efba5874269",
    "inference_worker.py": "d05668243f55236cbc70b55b9d40939d3b5e608f6f1b79636f7e881cbbace411",
    "cpu_probe.py": "71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf",
}

HELPER = '''

def generate_mesh(path, resolution, relax, retry, timeout=300):
    """One request owns this temporary path throughout; no response has been sent."""
    output, sample = path/"result", path/"input.png"
    if not retry:
        return MESH_WORKER.generate(output, sample, resolution, relax, timeout=timeout)
    deadline = time.monotonic() + timeout
    try:
        return MESH_WORKER.generate(output, sample, resolution, relax, timeout=timeout)
    except WorkerStopped:
        # The dead child is reaped before this runs. Never consume its partial files.
        if output.is_symlink() or output.is_file():
            output.unlink()
        elif output.is_dir():
            shutil.rmtree(output)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("mesh inference timed out") from None
        return MESH_WORKER.generate(output, sample, resolution, relax, timeout=remaining)
'''

def replace_exact(content, old, new):
    if content.count(old) != 1:
        raise ValueError("Expected exactly one pinned anchor")
    return content.replace(old, new)


def build(root):
    raw = {name: (root / name).read_bytes() for name in PINNED}
    if any(hashlib.sha256(value).hexdigest() != PINNED[name] for name, value in raw.items()):
        raise ValueError("Use a disposable copy of the pinned API and worker")
    worker = raw["inference_worker.py"].decode("utf-8")
    worker = replace_exact(worker, "import os\n", "import os\nimport time\n\n\n"
                           "class WorkerStopped(RuntimeError):\n"
                           '    """The child pipe disappeared before a result was received."""\n')
    worker = replace_exact(worker, "if self.process is None or not self.process.is_alive():",
                           "deadline = time.monotonic() + timeout\n        "
                           "if self.process is None or not self.process.is_alive():")
    worker = replace_exact(worker, "if not self.channel.poll(timeout):",
                           "remaining = deadline - time.monotonic()\n"
                           "            if remaining <= 0 or not self.channel.poll(remaining):")
    worker = replace_exact(worker, 'raise RuntimeError("mesh worker stopped") from error',
                           'raise WorkerStopped("mesh worker stopped") from error')
    api = raw["private_api.py"].decode("utf-8")
    api = replace_exact(api, "from inference_worker import InferenceWorker",
                       "from inference_worker import InferenceWorker, WorkerStopped\nimport shutil")
    api = replace_exact(api, "class BoundedServer(ThreadingHTTPServer):", HELPER + "\n\nclass BoundedServer(ThreadingHTTPServer):")
    api = replace_exact(api, 'MESH_WORKER.generate(path/"result", path/"input.png", int(resolution), self.path.endswith("-rig"))',
                        'generate_mesh(path, int(resolution), self.path.endswith("-rig"),\n'
                        '                                      os.getenv("FORGE_RETRY_WORKER_STOP") == "1")')
    for name, new in (("private_api.py", api), ("inference_worker.py", worker)):
        compile(new, name, "exec")
    for name, new in (("private_api.py", api), ("inference_worker.py", worker)):
        (root / name).write_bytes(new.encode("utf-8"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("disposable_api_copy", type=Path)
    build(p.parse_args().disposable_api_copy)
