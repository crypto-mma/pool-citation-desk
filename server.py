"""Local-only, dependency-free Solana pool citation service."""

import argparse
from datetime import datetime, timezone
import csv
from hashlib import sha256
from http import HTTPStatus
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server
import json
import mimetypes
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs
from urllib.request import HTTPRedirectHandler, Request, build_opener

from html import escape

from citation import LANGS, evidence_html, texts
from analysis import BASE, DEMO_BASE, base58_size, compare, latest_trade, obj, relation

ROOT = Path(__file__).resolve().parent
CAPTURES = Path(os.environ.get("POOL_OBSERVATIONS_DIR") or ROOT / ".observations").expanduser()
ARCHIVE = ROOT / "archives/partial"
DEFAULT_LANG = "en"
# Every error a person can see, in English (default) and Korean.
ERRORS = {
    "invalid": {
        "en": "Check the Solana pool address. It must be a 32-byte address written in base58.",
        "ko": "Solana 풀 주소 형식을 확인하세요. Base58로 표현한 32바이트 주소가 필요합니다.",
    },
    "auth": {
        "en": "CoinGecko Demo needs authentication, or the server’s Demo key was rejected.",
        "ko": "CoinGecko Demo 인증이 필요하거나 서버의 Demo 키가 거부되었습니다.",
    },
    "rate": {
        "en": "The public API rate limit was reached. Try again in a minute.",
        "ko": "공개 API의 요청 한도에 도달했습니다. 잠시 뒤 다시 조회하세요.",
    },
    "missing": {
        "en": "The public API could not find what was requested.",
        "ko": "공개 API에서 요청한 대상을 찾을 수 없습니다.",
    },
    "empty": {"en": "The API returned an empty result.", "ko": "API가 빈 결과를 반환했습니다."},
    "network": {"en": "Could not connect to the public API.", "ko": "공개 API에 연결하지 못했습니다."},
    "upstream": {"en": "The public API returned an error.", "ko": "공개 API가 오류를 반환했습니다."},
    "schema": {
        "en": "A required field is missing from the response.",
        "ko": "응답에서 필요한 필드를 확인할 수 없습니다.",
    },
    "unlisted": {
        "en": "There is no saved observation for this address. You can check it live.",
        "ko": "이 주소로 저장된 제보 사례가 없습니다. 실시간으로 조회할 수 있습니다.",
    },
    "storage": {
        "en": "The evidence store is unavailable. Existing links are kept. Check the storage space.",
        "ko": "근거 저장소에 접근할 수 없습니다. 기존 링크를 보존하고 저장 공간을 확인하세요.",
    },
    "not_on_first_page": {
        "en": "The entered pool address is not on the first page of the mint’s pool list.",
        "ko": "민트 목록 첫 페이지에서 입력한 풀 주소를 확인하지 못했습니다.",
    },
    "unreadable_pool": {
        "en": "Could not read the entered pool’s address or its base and quote mints.",
        "ko": "입력 풀의 주소 또는 base/quote 민트를 확인할 수 없습니다.",
    },
}


def pick_lang(*candidates):
    return next((c for c in candidates if c in LANGS), DEFAULT_LANG)


class Issue(Exception):
    def __init__(self, kind, sources=(), message=None):
        self.kind, self.sources = kind, list(sources)
        # `message` names an ERRORS entry when the default text for `kind` is too vague.
        self.messages = ERRORS[message or kind]
        super().__init__(self.messages["ko"])


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def read_capture(directory, name):
    text = (directory / (name + ".capture")).read_text()
    return dict(line.split("=", 1) for line in text.splitlines())


def cases():
    catalog = {}
    for directory in (ROOT / "evidence").iterdir():
        saved = read_capture(directory, "pools")
        addresses = [
            read_capture(directory, path.stem)["url"].split("/")[-2]
            for path in sorted(directory.glob("trades-?.capture"))
        ]
        catalog[directory.name] = dict(mint=saved["url"].split("/")[-2], addresses=addresses)
    return catalog


CASES = cases()


PARTIAL_ADDRESS = "F662n6Ac6EPcMzc6Ra5DMhoXo9U3utVX9fNUiGWnBXvA"
PARTIAL_CASE = "WEN/SAMO"


def archived_partial():
    # One genuine WEN/SAMO quote run, bounded by its captured start/end timestamps.
    with (ARCHIVE / "requests.tsv").open() as stream:
        rows = [
            r
            for r in list(csv.reader(stream, delimiter="\t"))[1:]
            if "2026-12-02T16:12:29Z" <= r[0] <= "2026-12-02T16:12:30Z"
        ]

    def read(url, label, sources):
        row = next(r for r in rows if r[1] == label and r[3] == url)
        base = ARCHIVE
        source = json.loads((base / Path(row[5]).name).read_bytes())
        source["receipt"] = row[5]
        sources.append(source)
        if source["http"] == 429:
            raise Issue("rate", sources)
        return json.loads((base / Path(row[4]).name).read_bytes())["data"], source

    result = live(PARTIAL_ADDRESS, "quote", reader=read)
    result["mode"] = "archive"
    return result


def catalog():
    return {**{s: v["addresses"][0] for s, v in CASES.items()}, PARTIAL_CASE: PARTIAL_ADDRESS}


def publish(result):
    # Make all source links on the immutable page content-addressed, including saved raw files.
    sources = []
    for src in result["sources"]:
        src = dict(src)
        for field in ("raw", "receipt"):
            path = src.get(field, "")
            if path.startswith("/evidence/"):
                file = ROOT / path[1:]
                src[field] = freeze(file.read_bytes(), file.suffix)
        sources.append(src)
    text = texts(result)
    html = evidence_html(dict(result, sources=sources), text)
    key = Path(freeze(html, ".html")).stem
    # `notice` and `limits` keep the original Korean contract for Python callers; the HTTP API
    # swaps in the requested language, and `text` always carries both.
    return dict(result, notice=text["ko"]["notice"], limits=text["ko"]["limits"], text=text, reportPath="reports/" + key)


def saved_reports():
    return [publish(saved(symbol)) for symbol in CASES] + [publish(archived_partial())]


def offline_script():
    raw = sorted((ROOT / "evidence").glob("*/*"))
    static = sorted(path for path in (ROOT / "static").rglob("*") if path.is_file())
    files = raw + static + sorted(ARCHIVE.glob("*")) + [ROOT / "analysis.py", ROOT / "server.py", ROOT / "citation.py"]
    revision = sha256()
    for path in files:
        revision.update(str(path.relative_to(ROOT)).encode() + b"\x00" + path.read_bytes())
    assets = ["/", "/app.js", "/style.css", "/strings.js", "/raw.html", "/raw.js", "/api/cases"]
    assets.extend("/" + path.relative_to(ROOT).as_posix() for path in raw)
    assets.extend("/" + path.relative_to(ROOT / "static").as_posix() for path in static
                  if path.parent == ROOT / "static/market-reference")
    assets.extend("/api/check?address=" + address + "&mode=saved" for address in catalog().values())
    for data in saved_reports():
        assets.append("/" + data["reportPath"])
        for src in data["sources"]:
            for key in ("raw", "receipt"):
                path = src.get(key)
                if path and path.startswith("/evidence/"):
                    file = ROOT / path[1:]
                    path = freeze(file.read_bytes(), file.suffix)
                if path:
                    assets.append(path)
    assets = sorted(set(assets))
    config = "const CACHE = " + json.dumps("pool-citation-" + revision.hexdigest()[:16]) + ";\n"
    config += "const ASSETS = " + json.dumps(assets) + ";\n"
    return config.encode() + (ROOT / "static/offline.js").read_bytes()


def saved_file(symbol, name, label):
    directory = ROOT / "evidence" / symbol
    meta = read_capture(directory, name)
    path = f"/evidence/{symbol}/{name}"
    data = json.loads((directory / (name + ".json")).read_bytes())
    return data, dict(
        label=label,
        url=meta["url"],
        at=meta["end"],
        start=meta["start"],
        http=int(meta["http"]),
        raw=path + ".json",
        receipt=path + ".capture",
    )


def freeze(payload, extension):
    key = sha256(payload).hexdigest() + extension
    CAPTURES.mkdir(parents=True, exist_ok=True)
    target = CAPTURES / key
    if not target.exists():
        with NamedTemporaryFile(dir=CAPTURES, delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            temp_path.write_bytes(payload)
            os.replace(temp_path, target)
        finally:
            temp_path.unlink(missing_ok=True)
    return "/observations/" + key


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirect()).open
ADDRESS = r"[1-9A-HJ-NP-Za-km-z]{32,44}"
ENDPOINT = re.compile(rf"(?:/pools/{ADDRESS}(?:/trades)?|/tokens/{ADDRESS}/pools\?page=1)")


def fetch(url, label, sources):
    base = next((b for b in (BASE, DEMO_BASE) if url.startswith(b + "/")), None)
    if not base or not ENDPOINT.fullmatch(url[len(base):]):
        raise Issue("invalid", sources)
    key = os.environ.get("COINGECKO_DEMO_API_KEY", "") if base == DEMO_BASE else ""
    request_headers = {"Accept": "application/json", "User-Agent": "PoolCitation/3"}
    if key and not re.fullmatch(r"[!-~]+", key):
        raise Issue("auth", sources)
    if key:
        request_headers["x-cg-demo-api-key"] = key
    start = now()
    status, body, headers = None, None, {}
    request = Request(url, headers=request_headers)
    try:
        with urlopen(request, timeout=9) as res:
            body, status, headers = res.read(), res.status, res.headers
    except HTTPError as err:
        body, status, headers = err.read(), err.code, err.headers
    except (URLError, TimeoutError, OSError):
        pass
    end = now()
    source = dict(
        label=label,
        url=url,
        start=start,
        at=end,
        http=status,
        serverDate=headers.get("Date"),
        retryAfter=headers.get("Retry-After"),
    )
    # An upstream echo must never become a shareable capture, even on error.
    sensitive = bool(key and (key.encode() in (body or b"") or any(
        key in str(v) for v in (source["serverDate"], source["retryAfter"])
    )))
    if sensitive:
        source.update(serverDate=None, retryAfter=None, omitted="credential protection")
        body = None
    data = None
    if body is not None:
        try:
            data = json.loads(body)
            ext = ".json"
        except (UnicodeDecodeError, ValueError):
            ext = ".txt"
        source["raw"] = freeze(body, ext)
    source["receipt"] = freeze(json.dumps(source, ensure_ascii=False, indent=2).encode(), ".json")
    sources.append(source)
    if status != 200:
        kind = "auth" if base == DEMO_BASE and status in (401, 403) else {None: "network", 404: "missing", 429: "rate"}.get(status, "upstream")
        raise Issue(kind, sources)
    if not isinstance(data, dict) or "data" not in data:
        raise Issue("schema", sources)
    return data["data"], source


def attach_trade(p, rows, source, mint, observed):
    p["tradeSource"] = source
    if not isinstance(rows, list):
        p.update(trade=None, tradeState="schema")
    else:
        t = latest_trade(rows, mint, observed)
        p.update(trade=t, tradeState="found" if t else "no_match" if rows else "empty")


def saved(symbol):
    data = CASES[symbol]
    payload, source = saved_file(symbol, "pools", "민트별 풀 목록")
    rows = payload["data"]
    primary = next(r for r in rows if r["attributes"]["address"] == data["addresses"][0])
    result = compare(primary, rows, data["mint"], source["at"], source["at"], data["addresses"][1:])
    sources = [source]
    for i, p in enumerate(result["pools"]):
        name = "trades-" + "abc"[i]
        label = "ABC"[i] + " 거래"
        if (ROOT / "evidence" / symbol / (name + "-attempt1.capture")).exists():
            _, prior = saved_file(symbol, name + "-attempt1", label + " 첫 요청")
            sources.append(prior)
        response, s = saved_file(symbol, name, label)
        sources.append(s)
        attach_trade(p, response["data"], s, data["mint"], source["at"])
    result.update(symbol=symbol, mode="saved", provider="geckoterminal", sources=sources)
    return result


def live(address, side, reader=None, provider="geckoterminal"):
    if provider not in ("geckoterminal", "demo"):
        raise Issue("invalid")
    base = DEMO_BASE if provider == "demo" else BASE
    read = reader or fetch
    sources = []
    detail = None
    try:
        detail, ds = read(f"{base}/pools/{address}", "제보 풀 상세", sources)
        if not detail:
            raise Issue("empty", sources)
        if obj(obj(detail).get("attributes")).get("address") != address:
            raise Issue("schema", sources)
        mint = relation(detail, side + "_token")
        if not mint:
            raise Issue("schema", sources)
    except Issue as err:
        known = CASES["SAMO"]
        if address != known["addresses"][0] or side != "base" or err.kind not in ("missing", "empty", "schema"):
            raise
        detail = None
        mint = known["mint"]
    rows, ps = read(f"{base}/tokens/{mint}/pools?page=1", "민트별 풀 목록", sources)
    if not isinstance(rows, list):
        raise Issue("schema", sources)
    if not rows:
        raise Issue("empty", sources)
    if detail is None:
        detail = next(
            (
                r
                for r in rows
                if obj(obj(r).get("attributes")).get("address") == address
                and relation(r, "base_token") == mint
            ),
            None,
        )
        if not detail:
            raise Issue("missing", sources, "not_on_first_page")
        ds = ps
    try:
        result = compare(detail, rows, mint, ps["at"], ds["at"])
    except ValueError as err:
        raise Issue("schema", sources, "unreadable_pool") from err
    primary = result["pools"][0]
    names = primary["name"].split("/")
    pos = 0 if primary["side"] == "base" else 1
    fallback = mint[:4] + "…" + mint[-4:]  # language-neutral when the pair name has no symbol
    symbol = (names[pos].strip().split() or [fallback])[0] if len(names) > pos else fallback
    symbol = next((s for s, c in CASES.items() if c["mint"] == mint), symbol)
    limited = False
    for i, p in enumerate(result["pools"]):
        if limited:
            p.update(trade=None, tradeState="skipped")
            continue
        try:
            trades, ts = read(f"{base}/pools/{p['address']}/trades", "ABC"[i] + " 거래", sources)
            attach_trade(p, trades, ts, mint, result["observed"])
        except Issue as err:
            limited = err.kind in ("rate", "network", "auth")
            p.update(trade=None, tradeState=err.kind, tradeSource=sources[-1])
    result.update(symbol=symbol, mode="live", provider=provider, sources=sources, fallback=ds is ps)
    return result


def response(status, body, mime):
    return status, body, mime


def localized(data, lang):
    return dict(data, notice=data["text"][lang]["notice"], limits=data["text"][lang]["limits"], lang=lang)


def as_json(value, status=200):
    return response(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode(), "application/json")


def strings():
    text = (ROOT / "static/strings.js").read_text()
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


TRANSLATABLE = re.compile(r'(<(\w+)[^>]*?\sdata-t="(\w+)"[^>]*>)([^<]*)(</\2>)')
TRANSLATABLE_ATTRS = re.compile(r'<[^>]*\sdata-ta="([\w:;-]+)"[^>]*>')


def index_page(lang):
    """Serve the English page as written, or the same page with another language filled in."""
    html = (ROOT / "static/index.html").read_text()
    if lang == "en":
        return html.encode()
    words = strings()[lang]

    def attributes(m):
        tag = m[0]
        for pair in m[1].split(";"):
            name, key = pair.split(":")
            tag = re.sub(rf'(\s{name}=")[^"]*"', lambda a: a[1] + escape(words[key]) + '"', tag)
        return tag

    html = html.replace('<html lang="en"', f'<html lang="{lang}"', 1)
    html = TRANSLATABLE.sub(lambda m: m[1] + escape(words[m[3]], quote=False) + m[5], html)
    return TRANSLATABLE_ATTRS.sub(attributes, html).encode()


def cookie_lang(cookie):
    match = re.search(r"(?:^|;\s*)pool_desk_lang=(en|ko)(?:;|$)", cookie or "")
    return match[1] if match else None


def route(path, query, cookie=""):
    params = parse_qs(query)
    lang = pick_lang(params.get("lang", [""])[0], cookie_lang(cookie))
    if path == "/sw.js":
        return response(200, offline_script(), "text/javascript")
    if path == "/api/cases":
        return as_json(catalog())
    if path == "/api/check":
        address = params.get("address", [""])[0].strip()
        try:
            if base58_size(address) != 32:
                raise Issue("invalid")
            mode = params.get("mode", [""])[0]
            if mode == "live":
                side = params.get("side", ["base"])[0]
                if side not in ("base", "quote"):
                    raise Issue("invalid")
                return as_json(localized(publish(live(address, side, provider=params.get("provider", ["geckoterminal"])[0])), lang))
            if mode != "saved":
                raise Issue("invalid")
            if address == PARTIAL_ADDRESS:
                return as_json(localized(publish(archived_partial()), lang))
            for symbol, case in CASES.items():
                if address == case["addresses"][0]:
                    return as_json(localized(publish(saved(symbol)), lang))
            raise Issue("unlisted")
        except Issue as err:
            code = {
                "invalid": 400,
                "unlisted": 404,
                "rate": 429,
                "auth": 403,
                "missing": 404,
                "empty": 422,
                "network": 503,
            }.get(err.kind, 502)
            return as_json(dict(kind=err.kind, message=err.messages[lang], messages=err.messages, sources=err.sources), code)
    if path == "/":
        return response(200, index_page(lang), "text/html")
    if path in ("/app.js", "/style.css", "/strings.js", "/raw.html", "/raw.js"):
        file = ROOT / "static" / path[1:]
    elif path in ("/census.html", "/census.js", "/census.css") or re.fullmatch(
            r"/census/(?:latest\.json|skipped\.json|runs/[0-9TZ]+\.json|objects/[0-9a-f]{64}\.json)", path):
        file = ROOT / "static" / path[1:]
    elif re.fullmatch(r"/market-reference/(?:reader\.js|manifest\.json|[0-9a-f]{64}\.json)", path):
        file = ROOT / "static" / path[1:]
    elif path in ("/resell.html", "/resell.js", "/resell.css") or re.fullmatch(
            r"/resell/(?:index\.json|results\.json|failures\.jsonl|runs/[0-9TZ]+/(?:t0-manifest\.json|tokens\.json|"
            r"ground-truth-[0-9]+\.json|chunks/[0-9a-f]{64}\.jsonl))", path):
        file = ROOT / "static" / path[1:]
    elif re.fullmatch(r"/evidence/(SAMO|BONK|MOTHER)/[a-z0-9-]+\.(json|capture)", path):
        file = ROOT / path[1:]
    elif re.fullmatch(r"/reports/[0-9a-f]{64}", path):
        file = CAPTURES / (path.rsplit("/", 1)[1] + ".html")
    elif re.fullmatch(r"/observations/[0-9a-f]{64}\.(json|txt|capture)", path):
        name = path.rsplit("/", 1)[1]
        file = CAPTURES / name
        if not file.is_file():
            file = ARCHIVE / name
    else:
        file = None
    if not file or not file.is_file():
        return response(404, b"Not found", "text/plain")
    return response(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "text/plain")


def application(environ, start_response):
    path, query = environ["PATH_INFO"], environ.get("QUERY_STRING", "")
    if environ["REQUEST_METHOD"] != "GET":
        start_response("405 Method Not Allowed", [("Allow", "GET")])
        return [b"GET only"]
    if path == "":
        start_response("308 Permanent Redirect", [("Location", environ.get("SCRIPT_NAME", "") + "/")])
        return [b""]
    try:
        status, body, mime = route(path, query, environ.get("HTTP_COOKIE", ""))
    except OSError:
        lang = pick_lang(parse_qs(query).get("lang", [""])[0], cookie_lang(environ.get("HTTP_COOKIE", "")))
        status, body, mime = as_json(
            {"kind": "storage", "message": ERRORS["storage"][lang], "messages": ERRORS["storage"]}, 507
        )
    if mime.startswith(("text/", "application/json")):
        mime += "; charset=utf-8"
    start_response(f"{status} {HTTPStatus(status).phrase}", [
        ("Content-Type", mime), ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
    ])
    return [body]


def mounted(mount):
    def app(environ, start_response):
        path = environ["PATH_INFO"]
        if path != mount and not path.startswith(mount + "/"):
            start_response("404 Not Found", [])
            return [b"Not found"]
        environ["SCRIPT_NAME"] = mount
        environ["PATH_INFO"] = path[len(mount):]
        return application(environ, start_response)
    return app


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.environ.get("POOL_PORT", "8765")))
    parser.add_argument("--base-path", default="", help="optional URL mount, e.g. /desk")
    args = parser.parse_args()
    mount = args.base_path.rstrip("/")
    if not re.fullmatch(r"(/[a-zA-Z0-9_-]+)*", mount):
        parser.error("--base-path must consist of slash-separated path segments")
    with make_server("127.0.0.1", args.port, mounted(mount), server_class=LocalServer) as server:
        print(f"Pool Citation Desk http://127.0.0.1:{server.server_port}{mount}/", flush=True)
        server.serve_forever()
