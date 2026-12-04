"""Export the WSGI app's real recorded cases and all their evidence for GitHub Pages."""

import argparse
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = Path(__file__).with_name("archive-runtime.js")
HASHED_FILE = re.compile(r"^[0-9a-f]{64}\.(?:html|capture|json|txt)$")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = ""
        self.links = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "html":
            self.language = attrs.get("lang", "")
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def publish_file(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def freeze_file(path, payload):
    if not HASHED_FILE.fullmatch(path.name) or digest(payload) != path.stem:
        raise ValueError(f"Content digest mismatch: {path.name}")
    if path.exists() and path.read_bytes() != payload:
        raise ValueError(f"Immutable file conflict: {path.name}")
    publish_file(path, payload)


def export_cases(output, server):
    def read(path, query=""):
        status, body, _mime = server.route(path, query)
        if status != 200:
            raise ValueError(f"WSGI {status}: {path}")
        return body

    catalog_body = read("/api/cases")
    catalog = json.loads(catalog_body)
    if not catalog:
        raise ValueError("Empty case catalog")
    publish_file(output / "data/cases.json", catalog_body)
    for symbol, address in catalog.items():
        if server.base58_size(address) != 32:
            raise ValueError(f"Invalid saved pool address for {symbol}")
        result = json.loads(read("/api/check", urlencode({"address": address, "mode": "saved"})))
        if result["mode"] not in {"saved", "archive"}:
            raise ValueError("Only genuine saved observations belong in this archive")
        report = result["reportPath"]
        if not re.fullmatch("reports/[0-9a-f]{64}", report):
            raise ValueError("Expected content-addressed report")
        html = read("/" + report)
        freeze_file(output / (report + ".html"), html)
        document = Page()
        document.feed(html.decode())
        for link in document.links:
            path = urlsplit(link).path
            if path.startswith("../observations/"):
                file = path.removeprefix("../")
                freeze_file(output / file, read("/" + file))
        for source in result["sources"]:
            for kind in ("raw", "receipt"):
                link = source.get(kind)
                if not link:
                    continue
                body = read(link)
                if link.startswith("/observations/"):
                    freeze_file(output / link.lstrip("/"), body)
                elif link.startswith("/evidence/"):
                    # Preserve the exact provider bytes and their request logs.
                    # Use a content-addressed file in this static response too.
                    name = digest(body) + Path(link).suffix
                    freeze_file(output / "observations" / name, body)
                    source[kind] = "/observations/" + name
                else:
                    raise ValueError(f"Unsupported evidence route: {link}")
        result["reportPath"] += ".html"
        publish_file(output / "data/check" / (address + ".json"),
                     json.dumps(result, ensure_ascii=False, allow_nan=False).encode())
    # Some UI controls reference versioned captures by their original paths.
    shutil.copytree(ROOT / "evidence", output / "evidence", dirs_exist_ok=True)
    return catalog


def copy_history(output, previous):
    for section in ("observations", "reports"):
        for old in (previous / section).glob("*"):
            if old.is_symlink() or not old.is_file():
                raise ValueError("Unexpected archive entry")
            freeze_file(output / section / old.name, old.read_bytes())
    for old in (previous / "market-reference").glob("*.json"):
        if HASHED_FILE.fullmatch(old.name):
            freeze_file(output / "market-reference" / old.name, old.read_bytes())


def export_interface(output):
    static = ROOT / "static"
    html = (static / "index.html").read_text()
    doc = Page()
    doc.feed(html)
    scripts = "\n".join(p.read_text() for p in static.rglob("*.js"))
    if doc.language.lower().split("-")[0] != "en" or not all(
        marker in scripts for marker in ("poolDeskHosting", "poolDeskFetch")
    ):
        raise ValueError("Expected the English DESIGNER interface with archive-aware controls.")
    for result_file in (output / "data/check").glob("*.json"):
        result = json.loads(result_file.read_bytes())
        report = Page()
        report.feed((output / result["reportPath"]).read_text())
        if report.language.lower().split("-")[0] != "en":
            raise ValueError("The archived evidence report must be available in English.")
    if "archive-runtime.js" in html or "</head>" not in html.lower():
        raise ValueError("Unexpected document head or duplicate archive runtime")
    for file in static.rglob("*"):
        if file.is_symlink() or any(p.startswith(".") for p in file.relative_to(static).parts):
            raise ValueError("Unexpected private or linked static entry")
        if file.is_file() and file.name not in {"index.html", "offline.js", "sw.js"}:
            publish_file(output / file.relative_to(static), file.read_bytes())
    # Run before deferred or module scripts even if the frontend changes its boot order.
    position = re.search(r"<head(?:\s[^>]*)?>", html, re.IGNORECASE)
    if not position:
        raise ValueError("Missing document head")
    script = '\n<script src="./archive-runtime.js"></script>\n'
    publish_file(output / "index.html", (html[:position.end()] + script + html[position.end():]).encode())
    publish_file(output / "archive-runtime.js", RUNTIME.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="a new, empty output directory")
    parser.add_argument("--previous", type=Path, help="prior gh-pages release, to retain immutable links")
    parser.add_argument("--fixtures-only", action="store_true", help="skip all product UI, for integration tests")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        parser.error("output must be new or empty")
    output.mkdir(parents=True, exist_ok=True)
    if args.previous:
        copy_history(output, args.previous)
    with TemporaryDirectory() as captures:
        os.environ["POOL_OBSERVATIONS_DIR"] = captures
        sys.path.insert(0, str(ROOT))
        import server
        catalog = export_cases(output, server)
    if not args.fixtures_only:
        export_interface(output)
    publish_file(output / ".nojekyll", b"")
    print(f"{len(catalog)} cases; {len(list((output / 'reports').glob('*')))} immutable reports; "
          f"{len(list((output / 'observations').glob('*')))} evidence objects")


if __name__ == "__main__":
    main()
