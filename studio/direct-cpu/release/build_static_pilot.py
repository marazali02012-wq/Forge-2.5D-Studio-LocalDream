"""Add a private pilot page beside the exact R70.34 root, never replacing it."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editor_ui.build import build, PIN  # noqa: E402

BASE_SHA = "dc9730cdeca630b61260a123e9568d3555780d23"
STUDIO = "https://forge-r70-editor-preview.onrender.com"
RELAY = "https://forge-upstash-relay-qa.onrender.com"
PILOT = "/3d-test/"
ROUTES = tuple({"source":p,"destination":RELAY+p,"type":"rewrite"}
               for p in ("/forge-ai/session","/forge-ai/generate"))


def package(source, directory):
    candidate=build(source)
    tag=b'<dialog id="f3-panel"'
    if candidate.count(tag)!=1:
        raise ValueError("Unexpected production panel.")
    directory.mkdir(exist_ok=False)
    (directory/"index.html").write_bytes(source)
    pilot=directory/"3d-test"
    pilot.mkdir()
    content=candidate.replace(tag,tag+b' data-f3-main-pilot="1"',1)
    (pilot/"index.html").write_bytes(content)
    return {"production_origin":STUDIO,"source_commit":BASE_SHA,"root_sha256":PIN,"pilot_route":PILOT,
            "pilot_sha256":sha256(content).hexdigest(),"proposed_routes":list(ROUTES),
            "rollback":{"remove_exact_routes":[x["source"] for x in ROUTES],
                        "restore_commit":BASE_SHA,"root_untouched":True}}


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("pinned_html",type=Path)
    p.add_argument("dist",type=Path)
    args=p.parse_args()
    print(json.dumps(package(args.pinned_html.read_bytes(),args.dist),indent=2))
