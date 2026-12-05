"""Build the experimental F01 dialog on the exact published R70.34 HTML."""
from hashlib import sha256
from pathlib import Path
import sys

PIN = "1408ee749aba12de378078d47395bcbfd2803f28015e7b39bb5c7dbc09b63516"
ROOT = Path(__file__).resolve().parent


def build(source):
    if sha256(source).hexdigest() != PIN:
        raise ValueError("Published base changed; review the insertions before rebasing.")
    html = source.decode("utf-8")
    for marker, content in (
        ("</head>", "<style>" + (ROOT / "panel.css").read_text() + "</style>"),
        ("// Dedicated view preserves", (ROOT / "panel.js").read_text() + "\n"),
    ):
        if html.count(marker) != 1:
            raise ValueError(f"Unexpected insertion point: {marker}")
        html = html.replace(marker, content + marker, 1)
    # The editor's inline script executes before the end of body.
    # Use the enclosing classic script rather than external model viewer scripts.
    start = html.rfind("<script", 0, html.index("let forgeAiBusy=false"))
    if start < 0 or "</script>" in html[start:html.index("let forgeAiBusy=false")]:
        raise ValueError("Classic editor script not found.")
    return (html[:start] + (ROOT / "panel.html").read_text() + html[start:]).encode("utf-8")


if __name__ == "__main__":
    Path(sys.argv[2]).write_bytes(build(Path(sys.argv[1]).read_bytes()))
