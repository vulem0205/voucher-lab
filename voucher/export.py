"""Write the same verified scenarios to a self-contained, read-only HTML demo."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

from .scenarios import Inputs, Snapshot


def integrity(content):
    return "sha256-" + b64encode(sha256(content.encode("utf8")).digest()).decode("ascii")


def build_page():
    assets = Path(__file__).parent/"static"
    view = Snapshot()
    cases = {}
    for cap in (5, 10, 20, 40):
        for pct in (0, 0.25, 0.5, 1, 2):
            settings = Inputs(capacity=cap, value=1, cost=pct/100)
            cases[f"{cap}/{pct}"] = view.scenario(settings).model_dump()
    json_text = json.dumps(cases, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    css = (assets/"style.css").read_text(encoding="utf8")
    code = (assets/"app.js").read_text(encoding="utf8")
    icon = "data:image/svg+xml;base64,"+b64encode((assets/"mark.svg").read_bytes()).decode("ascii")
    rules = (f"default-src 'none'; img-src data:; style-src '{integrity(css)}'; "
             f"script-src '{integrity(code)}'; base-uri 'none'; form-action 'none'")
    head = f'<meta http-equiv="Content-Security-Policy" content="{rules}"><style>{css}</style>'
    scripts = f'<script id="cases" type="application/json">{json_text}</script><script>{code}</script>'
    page = (assets/"index.html").read_text(encoding="utf8")
    return (page.replace('<link rel="stylesheet" href="/style.css">', head)
            .replace('"/mark.svg"', f'"{icon}"')
            .replace('<script src="/app.js" defer></script>', "")
            .replace("</body>", scripts+"</body>"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html path")
    html = build_page()
    with target.open("x", encoding="utf8", newline="\n") as output:
        output.write(html)
