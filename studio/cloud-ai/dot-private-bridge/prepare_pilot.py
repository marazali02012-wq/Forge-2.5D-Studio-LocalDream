"""Prepare a route-disabled Forge pilot package locally; never deploy."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib

FILES = ("queue.mjs", "editor.mjs", "pilot_auth.mjs")
SAFE = {
    "name": "forge-dot-bridge-lab",
    "main": "queue.mjs",
    "workers_dev": False,
    "preview_urls": False,
    "durable_objects": {"bindings": [{"name": "QUEUE", "class_name": "ForgePrivateQueue"}]},
    "migrations": [{"tag": "v1", "new_sqlite_classes": ["ForgePrivateQueue"]}],
}

def prepare(source: Path, dest: Path) -> dict:
    config = (source / "wrangler.toml.example").read_bytes()
    parsed = tomllib.loads(config.decode())
    date = parsed.pop("compatibility_date", None)
    if not isinstance(date, str) or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}", date):
        raise ValueError("Expected a pinned compatibility date")
    # TOML integers 0 compare equal to False in Python; require real booleans.
    if (parsed != SAFE or parsed.get("workers_dev") is not False
            or parsed.get("preview_urls") is not False):
        raise ValueError("Refusing non-isolated configuration")
    files = {item: (source / item).read_bytes() for item in FILES}
    # Emit only validated settings, never arbitrary comments or local files.
    files["wrangler.toml"] = (
        'name = "forge-dot-bridge-lab"\nmain = "queue.mjs"\n'
        f'compatibility_date = "{date}"\nworkers_dev = false\npreview_urls = false\n'
        '[[durable_objects.bindings]]\nname = "QUEUE"\nclass_name = "ForgePrivateQueue"\n'
        '[[migrations]]\ntag = "v1"\nnew_sqlite_classes = ["ForgePrivateQueue"]\n'
    ).encode()
    dest.mkdir(mode=0o700, exist_ok=False)
    for name, data in files.items():
        (dest / name).write_bytes(data)
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}
    report = {"worker": SAFE["name"], "workers_dev": False, "preview_urls": False, "sha256": manifest}
    (dest / "pilot-manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Path to a new directory")
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(Path(__file__).resolve().parent, args.destination), indent=2))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Pilot preparation refused ({type(exc).__name__})\n")
