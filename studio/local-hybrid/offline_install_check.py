"""Test runner: kernel-deny IP sockets before installing into an empty Forge directory."""
from pathlib import Path
import runpy
import sys

from network_guard import no_inet

if __name__ == "__main__":
    no_inet()
    print("Install socket guard: IPv4/IPv6 denied", flush=True)
    entry = Path(__file__).with_name("launch.py")
    sys.argv[0] = str(entry)
    runpy.run_path(str(entry), run_name="__main__")
