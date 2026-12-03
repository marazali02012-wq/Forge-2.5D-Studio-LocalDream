"""Keep a local queue's inherited fence through a single inference attempt."""
import os
import signal
import subprocess
import sys


def main():
    # The queue creates a new session for this helper and its children.
    # Refuse to send a group signal in any other process group.
    if os.getsid(0) != os.getpid() or os.getpgrp() != os.getpid():
        raise SystemExit("Queue guard needs its own process session.")
    try:
        returncode = subprocess.call(sys.argv[2:], timeout=int(sys.argv[1]))
    except subprocess.TimeoutExpired:
        os.killpg(os.getpgrp(), signal.SIGKILL)
        raise
    if returncode:
        # The engine can exit before its own subprocess does. Do not release
        # the inherited queue lock while any failed attempt is still running.
        os.killpg(os.getpgrp(), signal.SIGKILL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
