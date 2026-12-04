"""Build the moderator notice and a self-contained, read-only HTML observation.

Every user-facing string exists in English (default) and Korean. Numbers, UTC
times, addresses and hashes are formatted once and shared by both languages.
"""

from html import escape
from math import floor, log10
from urllib.parse import urlsplit

from analysis import BASE, DEMO_BASE

LANGS = ("en", "ko")
LETTERS = "ABC"


def utc(value):
    return value.replace("T", " ").removesuffix("Z") + " UTC"


def unknown(lang):
    return "unknown" if lang == "en" else "미상"


def amount(value, significant=7, lang="ko"):
    if value is None:
        return unknown(lang)
    digits = max(0, significant - 1 - floor(log10(value))) if value > 0 else 0
    return (
        "$" + format(value, f",.{min(100, digits)}f").rstrip("0").rstrip(".") if digits else f"${value:,.0f}"
    )


def dex(pool, lang="ko"):
    return {"orca": "Orca", "raydium": "Raydium", "meteora": "Meteora", "zerofi": "ZeroFi"}.get(
        pool["dex"], pool["dex"] or ("unknown DEX" if lang == "en" else "DEX 미상")
    )


def short(value):
    return value[:4] + "…" + value[-4:] if value and len(value) > 12 else value or ""


def mode_name(result, lang, brief=False):
    """Say what kind of record this is. A replay must never read as a live request."""
    provider = "CoinGecko Demo" if result.get("provider") == "demo" else "GeckoTerminal"
    if lang == "en" and brief:
        return {"live": "live read", "archive": "saved observation of a past live read", "saved": "saved observation"}[
            result["mode"]
        ]
    if lang == "en":
        return {
            "live": f"Live {provider} read",
            "archive": "Saved observation of a past live read",
            "saved": "Saved observation",
        }[result["mode"]]
    return {"live": "실시간 조회", "archive": "과거 실시간 관측", "saved": "저장 사례"}[result["mode"]]


VERDICTS = {
    "en": {
        "inactive": "Don’t quote this price.",
        "confirmed": "OK to quote. Another DEX agrees.",
        "single": "Quote it as this pool’s price only.",
        "thin": "Too little trading to quote.",
        "unknown": "Hold. Trade or reserve data is missing.",
        "unpriced": "No USD price to quote.",
    },
    "ko": {
        "inactive": "제보 풀의 최근 체결가 인용 보류",
        "confirmed": "복수 DEX에서 가격 교차 확인",
        "single": "제보 풀의 표시가만 인용 가능",
        "thin": "제보 풀의 거래 근거 부족",
        "unknown": "제보 풀의 판정 보류",
        "unpriced": "USD 가격 비교 보류",
    },
}


def limits(result, lang="ko"):
    items = []
    for i, pool in enumerate(result["pools"]):
        state = pool["tradeState"]
        if state in ("found", "empty"):
            continue
        http = pool.get("tradeSource", {}).get("http")
        key = (
            "skipped"
            if state == "skipped"
            else "no_match"
            if state == "no_match"
            else "http"
            if http and http != 200
            else "network"
            if state == "network"
            else "schema"
        )
        name = f"{LETTERS[i]} {dex(pool, lang)} {pool['name']} ({pool['address']})"
        if lang == "en":
            reason = {
                "skipped": "not attempted",
                "no_match": "found no matching record before the observation time",
                "http": f"returned HTTP {http}",
                "network": "could not connect",
                "schema": "returned unknown fields",
            }[key]
            items.append(f"{name}: latest-trade lookup {reason}")
        else:
            reason = {
                "skipped": "미시도",
                "no_match": "기준 시각까지 일치 기록 없음",
                "http": f"HTTP {http}",
                "network": "연결 실패",
                "schema": "응답 필드 미상",
            }[key]
            items.append(f"{name} 최근 체결 조회 {reason}")
    return items


def notice(result, lang="ko"):
    a = result["pools"][0]
    symbol, verdict = result["symbol"], result["verdict"]
    value = amount(a["price"], lang=lang)
    ratio = result["ratio"]
    if lang == "en":
        if verdict == "inactive":
            comparison = f" ({ratio:,.2f}× the comparison pool)" if ratio is not None else ""
            return (
                f"{symbol} reported pool shows {value}{comparison}. It had 0 trades in 24 hours, "
                "so hold off quoting it as a recent trade price."
            )
        if verdict == "confirmed":
            return (
                f"{symbol} reported pool shows {value}. Another DEX corroborates it: "
                f"{result['within']} of {result['others']} other eligible pools on the first page are within 1%."
            )
        if verdict == "single":
            return (
                f"{symbol}: quote only the reported pool’s price of {value}. "
                f"{result['eligible']} of {result['returned']} rows on the first page is eligible, "
                "so it is not corroborated."
            )
        if verdict == "thin":
            return (
                f"{symbol} reported pool shows {value}. It misses the trade and reserve thresholds, "
                "so hold off quoting it as a representative price."
            )
        if verdict == "unpriced":
            return f"{symbol}: the reported pool has no positive USD price, so hold off quoting a price."
        return f"{symbol}: the reported pool’s trades or reserve are unknown, so hold off quoting a price."
    if verdict == "inactive":
        comparison = f" (비교 풀의 {ratio:,.2f}배)" if ratio is not None else ""
        return f"{symbol} 제보 풀 표시가 {value}{comparison}. 24시간 거래가 0건이라 최근 체결가 인용을 보류합니다."
    if verdict == "confirmed":
        return (
            f"{symbol} 제보 풀 표시가 {value}. 다른 DEX에서도 교차 확인됐고, "
            f"첫 페이지의 다른 적격 {result['others']}개 중 {result['within']}개가 1% 이내입니다."
        )
    if verdict == "single":
        return (
            f"{symbol}은 제보 풀의 표시가 {value}만 인용합니다. 첫 페이지 {result['returned']}행 중 "
            f"적격 {result['eligible']}개로 교차 확인은 보류합니다."
        )
    if verdict == "thin":
        return f"{symbol} 제보 풀 표시가 {value}. 거래·준비금 기준에 미달해 대표 가격 인용을 보류합니다."
    if verdict == "unpriced":
        return f"{symbol} 제보 풀의 양수 USD 표시가를 확인할 수 없어 가격 인용을 보류합니다."
    return f"{symbol} 제보 풀의 거래 또는 준비금이 미상으로 가격 인용을 보류합니다."


def limits_line(gaps, lang):
    if not gaps:
        return ""
    return " · ".join(gaps) + (". Those trades are unverified." if lang == "en" else ". 해당 체결 미확인.")


def observed_line(result, lang):
    provider = "CoinGecko Demo" if result.get("provider") == "demo" else "GeckoTerminal"
    word = "Observed" if lang == "en" else "관측"
    return f"{word} {utc(result['observed'])} · {mode_name(result, lang, brief=True)} · {provider}"


def copy_body(result, lang):
    """The notice a moderator pastes, without the evidence line (its URL is known only to the browser)."""
    gaps = limits(result, lang)
    return "\n".join(filter(None, [notice(result, lang), limits_line(gaps, lang), observed_line(result, lang)]))


def texts(result):
    return {
        lang: dict(
            verdict=VERDICTS[lang][result["verdict"]],
            notice=notice(result, lang),
            limits=limits(result, lang),
            body=copy_body(result, lang),
        )
        for lang in LANGS
    }


def source_label(source, result, sources, lang):
    """Name a request from its URL so stored receipts never need translating."""
    url = source["url"]
    if "/tokens/" in url:
        return "Pools for this mint" if lang == "en" else "민트별 풀 목록"
    if url.endswith("/trades"):
        address = urlsplit(url).path.split("/pools/")[-1].split("/")[0]
        index = next((i for i, p in enumerate(result["pools"]) if p["address"] == address), None)
        letter = LETTERS[index] if index is not None else "?"
        label = f"{letter} trades" if lang == "en" else f"{letter} 거래"
        later = sources[sources.index(source) + 1:] if source in sources else []
        if any(s["url"] == url for s in later):
            label += " (first attempt)" if lang == "en" else " 첫 요청"
        return label
    return "Reported pool detail" if lang == "en" else "제보 풀 상세"


def link(href, title, attrs=""):
    return f'<a href="{escape(href, quote=True)}"{attrs}>{escape(title)}</a>'


def fixed(path):
    # The report lives exactly one directory below the app mount, so every link is relative.
    return ".." + path


def raw_viewer(source, lang):
    raw, receipt = source["raw"].rsplit("/", 1)[1], source["receipt"].rsplit("/", 1)[1]
    return f"../raw.html?file={raw}&receipt={receipt}&lang={lang}"


def count(value, lang):
    if value is None:
        return unknown(lang)
    return f"{value:,.0f}" if lang == "en" else f"{value:,.0f}건"


def money(value, lang):
    if value is None:
        return unknown(lang)
    return amount(value, 5, lang) if 0 < value < 0.1 else f"${value:,.2f}"


E = {
    "en": dict(
        app="Pool Citation Desk", kind="Read-only evidence", other="KO", other_lang="ko",
        no_new="Opening this page requests no new prices.",
        notice="Notice text", observed="Observed", record="Record", data="Data", mint="Token mint",
        sample="Sample", sample_v="First page: {returned} rows, {eligible} eligible.",
        ratio="A is {ratio}× B.", gap="B differs from A by {gap}%.",
        address="This page", address_v="Its address is the SHA-256 of these bytes. Each raw response is named by its own SHA-256.",
        pools="Pools at observation time", trades="Latest recorded trades", requests="Requests",
        pool="Pool", dex="DEX", price="Price USD", t24="24h trades", v24="24h volume", reserve="Reserve", row="Source",
        list_row="list row {n}", detail="pool detail", reported="reported", comparison="comparison",
        time="Time (UTC)", type="Type", value="Value", signature="Signature", buy="buy", sell="sell",
        empty="Empty response · last trade time unknown", skipped="Not attempted", none="No matching trade",
        same="Same transaction", tx="{n} signatures recorded · {u} unique {tx_word}",
        request="Request", http="HTTP", received="Received (UTC)", raw="Raw response (SHA-256)", receipt="Receipt",
        no_body="no body received", no_status="no response", bytes="bytes",
        not_called="Not attempted · no time, status or raw response",
        note="Raw responses open the bytes as received. Public API values and live pool pages may have changed since.",
        title="{symbol} price report · evidence",
    ),
    "ko": dict(
        app="풀 대조실", kind="읽기 전용 근거", other="EN", other_lang="en",
        no_new="이 페이지를 열어도 새 가격을 요청하지 않습니다.",
        notice="공지 문안", observed="관측", record="기록", data="데이터", mint="대상 민트",
        sample="표본", sample_v="첫 페이지 {returned}행, 적격 {eligible}개.",
        ratio="A/B {ratio}배.", gap="A 대비 B 차이 {gap}%.",
        address="이 페이지", address_v="주소는 이 바이트의 SHA-256입니다. 각 원응답의 이름도 자기 SHA-256입니다.",
        pools="관측 당시 풀", trades="최근 수록 체결", requests="요청별 수집 기록",
        pool="풀", dex="DEX", price="1개 표시가", t24="24h 거래", v24="24h 거래대금", reserve="풀 준비금", row="출처",
        list_row="민트 목록 {n}행", detail="풀 상세", reported="제보 풀", comparison="비교 풀",
        time="시각 (UTC)", type="방향", value="금액", signature="서명", buy="매수", sell="매도",
        empty="응답 0행 · 마지막 체결 시각 미상", skipped="최근 체결 조회 미시도 · 미확인", none="최근 체결 미확인",
        same="같은 트랜잭션", tx="위 최근 거래 서명 {n}개 기록 · 고유 트랜잭션 {u}건",
        request="요청", http="HTTP", received="수신 (UTC)", raw="당시 원응답 (SHA-256)", receipt="수집 기록",
        no_body="수신 본문 없음", no_status="응답 없음", bytes="바이트",
        not_called="미호출 · 수집 시각·HTTP 상태·원응답 없음",
        note="당시 원응답은 수집한 바이트를 그대로 엽니다. 공개 API와 현재 풀 페이지의 값은 변할 수 있습니다.",
        title="{symbol} 가격 제보 근거",
    ),
}


def evidence_section(result, text, lang):
    t = E[lang]
    direct = result.get("provider") == "demo"
    credit = ("Powered by " + link("https://www.coingecko.com/en/api", "CoinGecko API") if direct else
              "On-chain data provided by " + link("https://www.geckoterminal.com", "GeckoTerminal"))
    pools = result["pools"]
    a = pools[0]
    pool_rows = []
    for i, p in enumerate(pools):
        role = t["reported"] if i == 0 else t["comparison"]
        origin = t["list_row"].format(n=p["row"]) if p["row"] else t["detail"]
        mark = ' class="mark"' if i == 0 else ""
        pool_rows.append(
            f'<tr{mark}><td data-l="{t["pool"]}"><b>{LETTERS[i]}</b> '
            + link("https://www.geckoterminal.com/solana/pools/" + p["address"], p["name"])
            + f'<small>{escape(role)} · <code title="{escape(p["address"])}">{escape(short(p["address"]))}</code></small></td>'
            f'<td data-l="{t["dex"]}">{escape(dex(p, lang))}</td>'
            f'<td class="n" data-l="{t["price"]}">{escape(amount(p["price"], lang=lang))}</td>'
            f'<td class="n" data-l="{t["t24"]}">{escape(count(p["count"], lang))}</td>'
            f'<td class="n" data-l="{t["v24"]}">{escape(money(p["volume"], lang))}</td>'
            f'<td class="n" data-l="{t["reserve"]}">{escape(money(p["reserve"], lang))}</td>'
            f'<td data-l="{t["row"]}">{escape(origin)} · {escape(p["side"])} · {escape(utc(p["observed"]))}</td></tr>'
        )
    signatures = [p["trade"]["signature"] for p in pools if p["trade"] and p["trade"].get("signature")]
    repeated = {s for s in signatures if signatures.count(s) > 1}
    trade_rows = []
    for i, p in enumerate(pools):
        tx = p["trade"]
        if tx:
            side = t.get(tx.get("side") or "", "")
            sig = tx.get("signature")
            sig_html = (
                link("https://explorer.solana.com/tx/" + sig, short(sig), f' title="{escape(sig)}" class="mono"')
                + (f'<small class="same">{t["same"]}</small>' if sig in repeated else "")
                if sig else "—"
            )
            trade_rows.append(
                f'<tr><td data-l="{t["pool"]}"><b>{LETTERS[i]}</b> {escape(dex(p, lang) + " " + p["name"])}</td>'
                f'<td class="n" data-l="{t["time"]}">{escape(utc(tx["at"]).removesuffix(" UTC"))}</td>'
                f'<td data-l="{t["type"]}">{escape(side) or "—"}</td>'
                f'<td class="n" data-l="{t["price"]}">{escape(amount(tx["price"], lang=lang))}</td>'
                f'<td class="n" data-l="{t["value"]}">{escape(money(tx.get("usd"), lang))}</td>'
                f'<td data-l="{t["signature"]}">{sig_html}</td></tr>'
            )
        else:
            state = p["tradeState"]
            label = t["empty"] if state == "empty" else t["skipped"] if state == "skipped" else t["none"]
            trade_rows.append(
                f'<tr><td data-l="{t["pool"]}"><b>{LETTERS[i]}</b> {escape(dex(p, lang) + " " + p["name"])}</td>'
                f'<td colspan="5" class="muted">{escape(label)}</td></tr>'
            )
    tx_note = (
        f'<p class="muted">{escape(t["tx"].format(n=len(signatures), u=len(set(signatures)), tx_word="transaction" if len(set(signatures)) == 1 else "transactions"))}</p>'
        if signatures
        else ""
    )
    request_rows = []
    for s in result["sources"]:
        status = f"{s['http']}" if s["http"] is not None else t["no_status"]
        if s.get("raw"):
            raw_name = s["raw"].rsplit("/", 1)[1]
            raw = link(raw_viewer(s, lang), short(raw_name.split(".")[0]), ' class="mono"') + " · " + link(
                fixed(s["raw"]), t["bytes"]
            )
        else:
            raw = escape(t["no_body"])
        request_rows.append(
            f'<tr><td data-l="{t["request"]}">{escape(source_label(s, result, result["sources"], lang))}'
            f'<small class="url">{link(s["url"], s["url"])}</small></td>'
            f'<td class="n{" warn" if s["http"] != 200 else ""}" data-l="{t["http"]}">{escape(status)}</td>'
            f'<td class="n" data-l="{t["received"]}">{escape(utc(s["at"]).removesuffix(" UTC"))}</td>'
            f'<td data-l="{t["raw"]}">{raw}</td><td data-l="{t["receipt"]}">{link(fixed(s["receipt"]), t["receipt"])}</td></tr>'
        )
    for i, p in enumerate(pools):
        if p["tradeState"] == "skipped":
            url = f"{DEMO_BASE if direct else BASE}/pools/{p['address']}/trades"
            label = f"{LETTERS[i]} trades" if lang == "en" else f"{LETTERS[i]} 거래"
            request_rows.append(
                f'<tr><td data-l="{t["request"]}">{escape(label)}<small class="url">{link(url, url)}</small></td>'
                f'<td colspan="4" class="warn">{escape(t["not_called"])}</td></tr>'
            )
    sample = t["sample_v"].format(returned=result["returned"], eligible=result["eligible"])
    if result["ratio"] is not None:
        sample += " " + t["ratio"].format(ratio=f"{result['ratio']:,.2f}")
    if result["gap"] is not None:
        sample += " " + t["gap"].format(gap=f"{result['gap']:.3f}")
    hold = result["verdict"] != "confirmed"
    gaps = text["limits"]
    gap_html = f'<p class="warn">{escape(limits_line(gaps, lang))}</p>' if gaps else ""
    other = t["other_lang"]
    return f"""<div class="lang" id="{lang}" lang="{lang}">
<header><div class="w"><span><b>{t["app"]}</b> · {t["kind"]}</span><a href="#{other}" hreflang="{other}" lang="{other}">{t["other"]}</a></div></header>
<main class="w"><p class="muted">{escape(mode_name(result, lang))}, {escape(utc(result["observed"]))}. {t["no_new"]}</p>
<h1 class="{'hold' if hold else 'ok'}">{escape(text["verdict"])}</h1>
<p class="lead">{escape(text["notice"])}</p>{gap_html}
<dl>
<dt>{t["observed"]}</dt><dd>{escape(utc(result["observed"]))}</dd>
<dt>{t["record"]}</dt><dd>{escape(mode_name(result, lang))}</dd>
<dt>{t["data"]}</dt><dd>{credit}</dd>
<dt>{t["mint"]}</dt><dd><code>{escape(result["mint"])}</code></dd>
<dt>{t["sample"]}</dt><dd>{escape(sample)}</dd>
<dt>{t["notice"]}</dt><dd><p class="quote">{escape(text["body"])}</p></dd>
<dt>{t["address"]}</dt><dd>{t["address_v"]}</dd>
</dl>
<h2>{t["pools"]}</h2>
<table><thead><tr><th>{t["pool"]}</th><th>{t["dex"]}</th><th class="n">{t["price"]}</th><th class="n">{t["t24"]}</th><th class="n">{t["v24"]}</th><th class="n">{t["reserve"]}</th><th>{t["row"]}</th></tr></thead><tbody>{"".join(pool_rows)}</tbody></table>
<h2>{t["trades"]}</h2>
<table><thead><tr><th>{t["pool"]}</th><th class="n">{t["time"]}</th><th>{t["type"]}</th><th class="n">{t["price"]}</th><th class="n">{t["value"]}</th><th>{t["signature"]}</th></tr></thead><tbody>{"".join(trade_rows)}</tbody></table>{tx_note}
<h2>{t["requests"]}</h2>
<table class="req"><thead><tr><th>{t["request"]}</th><th class="n">{t["http"]}</th><th class="n">{t["received"]}</th><th>{t["raw"]}</th><th>{t["receipt"]}</th></tr></thead><tbody>{"".join(request_rows)}</tbody></table>
<p class="muted">{t["note"]}</p>
<footer><p>{credit}</p></footer></main></div>"""


STYLE = """
:root{color-scheme:light dark;--bg:#fff;--ink:#16181d;--sub:#5d6370;--line:#e3e5e9;--tint:#f5f6f8;--accent:#2450c7;--hold:#9a4a0b}
@media (prefers-color-scheme:dark){:root{--bg:#121418;--ink:#eceef2;--sub:#9aa1ad;--line:#2b2f37;--tint:#1a1d23;--accent:#8fb0ff;--hold:#e7a868}}
*{box-sizing:border-box}html{background:var(--bg);overflow-x:clip}a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}body{overflow-x:clip;margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Pretendard","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;font-variant-numeric:tabular-nums}
:lang(ko){word-break:keep-all}a{color:var(--accent);text-underline-offset:3px}::selection{background:var(--accent);color:var(--bg)}
.w{max-width:1040px;margin:0 auto;padding:0 16px}header{border-bottom:1px solid var(--line)}header .w{display:flex;justify-content:space-between;align-items:center;min-height:52px;font-size:14px;color:var(--sub)}header b{color:var(--ink)}
#ko{display:none}#ko:target{display:block}#ko:target~#en{display:none}
main{padding-bottom:48px}main>p.muted:first-child{margin:24px 0 8px}
h1{font-size:clamp(28px,4vw,40px);line-height:1.15;letter-spacing:-.02em;margin:0 0 12px;text-wrap:balance}h1.hold{color:var(--hold)}h1.ok{color:var(--accent)}
h2{font-size:18px;margin:40px 0 8px;text-wrap:balance}.lead{font-size:18px;margin:0 0 8px;text-wrap:pretty}
.muted{color:var(--sub);font-size:14px}.warn{color:var(--hold)}
code,.mono,.url{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:13px}code{overflow-wrap:anywhere}
dl{display:grid;grid-template-columns:minmax(120px,180px) 1fr;margin:24px 0 0;border-top:1px solid var(--line)}
dt,dd{margin:0;padding:10px 0;border-bottom:1px solid var(--line)}dt{color:var(--sub);font-size:14px;padding-right:16px}
.quote{margin:0;white-space:pre-line;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;font-size:14px}th{color:var(--sub);font-weight:500;text-align:left;padding:8px 10px 8px 0;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:10px 10px 10px 0;border-bottom:1px solid var(--line);vertical-align:top}.n{text-align:right;white-space:nowrap}
tr.mark td{background:var(--tint)}td:first-child,th:first-child{padding-left:8px}td b{display:inline-block;width:1.4em}td small{display:block;color:var(--sub);font-size:12px;margin-top:2px}
td small.url{overflow-wrap:anywhere;max-width:44ch}td small.same{color:var(--hold)}
footer{margin-top:32px;border-top:1px solid var(--line);font-size:14px;color:var(--sub)}
@media (max-width:640px){dl{grid-template-columns:1fr}dt{border-bottom:0;padding-bottom:0}
table,thead,tbody,tr,td{display:block}thead{display:none}tr{border-bottom:1px solid var(--line);padding:8px 0}td{border:0;padding:2px 0;display:flex;justify-content:space-between;gap:12px;text-align:right}
td::before{content:attr(data-l);color:var(--sub);text-align:left;white-space:nowrap}td:first-child{display:block;text-align:left;font-weight:600}td:first-child::before{content:none}
td:first-child{padding-left:0}td[colspan]{display:block;text-align:left}td[colspan]::before{content:none}td small.url{max-width:none}.n{white-space:normal}}
"""


def evidence_html(result, text):
    sections = "\n".join(evidence_section(result, text[lang], lang) for lang in ("ko", "en"))
    title = escape(E["en"]["title"].format(symbol=result["symbol"]) + " · Pool Citation Desk")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><meta name="description" content="Read-only record of one Solana pool price check: verdict, pools, latest trades and raw API responses."><title>{title}</title><style>{STYLE}</style>
{sections}
</html>""".encode()
