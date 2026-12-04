"""Build a short notice and a self-contained, read-only HTML observation."""

from html import escape
from math import floor, log10
from urllib.parse import urlsplit

from analysis import BASE, DEMO_BASE


def utc(value):
    return value.replace("T", " ").removesuffix("Z") + " UTC"


def amount(value, significant=7):
    if value is None:
        return "미상"
    digits = max(0, significant - 1 - floor(log10(value))) if value > 0 else 0
    return (
        "$" + format(value, f",.{min(100, digits)}f").rstrip("0").rstrip(".") if digits else f"${value:,.0f}"
    )


def dex(pool):
    return {"orca": "Orca", "raydium": "Raydium", "meteora": "Meteora"}.get(
        pool["dex"], pool["dex"] or "DEX 미상"
    )


def limits(result):
    items = []
    for i, pool in enumerate(result["pools"]):
        state = pool["tradeState"]
        if state in ("found", "empty"):
            continue
        source = pool.get("tradeSource", {})
        http = source.get("http")
        reason = (
            "미시도"
            if state == "skipped"
            else "기준 시각까지 일치 기록 없음"
            if state == "no_match"
            else f"HTTP {http}"
            if http and http != 200
            else "연결 실패"
            if state == "network"
            else "응답 필드 미상"
        )
        items.append(f"{'ABC'[i]} {dex(pool)} {pool['name']} ({pool['address']}) 최근 체결 조회 {reason}")
    return items


def notice(result):
    a = result["pools"][0]
    symbol, verdict = result["symbol"], result["verdict"]
    value = amount(a["price"])
    if verdict == "inactive":
        ratio = result["ratio"]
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


def link(href, title):
    return f'<a href="{escape(href, quote=True)}">{escape(title)}</a>'


def fixed(path, title):
    # The report lives exactly one directory below the app mount.
    return link(".." + path, title)


def metric(value, money=False):
    if value is None:
        return "미상"
    if money:
        return amount(value, 5) if 0 < value < 0.1 else f"${value:,.2f}"
    return f"{value:,.0f}건"


def evidence_html(result, summary, gaps):
    direct = result.get("provider") == "demo"
    credit = ("Powered by " + link("https://www.coingecko.com/en/api", "CoinGecko API") if direct else
              "On-chain data provided by " + link("https://www.geckoterminal.com", "GeckoTerminal"))
    rows = []
    for i, p in enumerate(result["pools"]):
        name = f"{'ABC'[i]} · {dex(p)} {p['name']}"
        tx = p["trade"]
        state = p["tradeState"]
        trade = (
            "응답 0행 · 마지막 체결 시각 미상"
            if state == "empty"
            else "최근 체결 조회 미시도 · 미확인"
            if state == "skipped"
            else "최근 체결 미확인"
        )
        if tx:
            trade = escape(utc(tx["at"]) + " · " + amount(tx["price"]))
            if tx.get("signature"):
                trade += " · " + link(
                    "https://explorer.solana.com/tx/" + tx["signature"], "Solana 체결 서명 ↗"
                )
        origin = f"민트 목록 {p['row']}행" if p["row"] else "풀 상세"
        rows.append(
            f"<article><h3>{escape(name)}</h3><code>{escape(p['address'])}</code>"
            f"<p>{escape(origin)} · {p['side']} 민트 · {escape(utc(p['observed']))}</p>"
            f"<p><b>토큰 1개 {amount(p['price'])}</b> · 24시간 거래 {metric(p['count'])} / "
            f"{metric(p['volume'], True)} · 준비금 {metric(p['reserve'], True)}</p>"
            f"<p>{trade}</p>"
            + link("https://www.geckoterminal.com/solana/pools/" + p["address"], "현재 풀 페이지 ↗")
            + "</article>"
        )
    sources = []
    for s in result["sources"]:
        address = urlsplit(s["url"]).path.split("/pools/")[-1].split("/")[0]
        pool = next((p for p in result["pools"] if p["address"] == address), None)
        name = f" · {dex(pool)} {pool['name']}" if pool else ""
        status = f"HTTP {s['http']}" if s["http"] is not None else "HTTP 응답 없음"
        raw = fixed(s["raw"], "당시 원응답") if s.get("raw") else "수신 본문 없음"
        receipt = fixed(s["receipt"], "수집 기록")
        sources.append(
            f'<article class="source"><h3>{escape(s["label"] + name)} · {status}</h3>'
            f"<p>수집 시작 <time>{escape(utc(s['start']))}</time> · 수신 종료 <time>{escape(utc(s['at']))}</time></p>"
            f'<p>{raw} · {receipt}</p><p class="url">{link(s["url"], s["url"])}</p></article>'
        )
    for i, p in enumerate(result["pools"]):
        if p["tradeState"] == "skipped":
            url = f"{DEMO_BASE if direct else BASE}/pools/{p['address']}/trades"
            sources.append(
                f"<article><h3>{'ABC'[i]} 최근 체결 · 미시도</h3><p>{escape(dex(p) + ' ' + p['name'])} · "
                f'수집 시각·HTTP 상태·원응답 없음</p><p class="url">미호출 경로 {link(url, url)}</p></article>'
            )
    title = escape(result["symbol"] + " 가격 제보 근거")
    mode = {"live": "실시간 관측 보관본", "archive": "과거 실시간 관측 보관본", "saved": "저장 관측"}[result["mode"]]
    gap_html = '<p class="gap">' + escape(" · ".join(gaps) + ". 해당 체결 미확인.") + "</p>" if gaps else ""
    hashes = [p["trade"]["signature"] for p in result["pools"] if p["trade"] and p["trade"].get("signature")]
    tx_note = (
        f"<p>위 최근 거래 서명 {len(hashes)}개 기록 · 고유 트랜잭션 {len(set(hashes))}건</p>"
        if hashes
        else ""
    )
    ratio = f" · A/B {result['ratio']:,.2f}배" if result["ratio"] is not None else ""
    gap = f" · A 대비 B 차이 {result['gap']:.3f}%" if result["gap"] is not None else ""
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 풀 대조실</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f7f1;color:#1e372d;font:16px/1.6 system-ui,sans-serif;overflow-wrap:anywhere}}header{{background:#183d32;color:white;padding:1rem max(5vw,calc((100vw - 960px)/2));font-weight:700}}main{{max-width:992px;margin:auto;padding:1.3rem 1rem 3rem}}h1,h2,h3,p{{margin:.4em 0}}h1{{letter-spacing:-.05em}}h2{{margin-top:1.2em;font-size:1.22rem}}h3{{font-size:1rem}}article,section.lead{{border:1px solid #ced9ce;border-radius:10px;padding:.8rem 1rem;background:white;margin:.5rem 0}}section.lead{{background:#eaf2e1}}a{{color:#22583d}}code,.url{{font-size:.82rem}}.gap{{color:#6d3a09}}.pools{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(265px,100%),1fr));gap:8px}}article p{{font-size:.9rem}}time{{white-space:nowrap}}
</style><header>풀 대조실 · 읽기 전용 근거</header><main><p>{mode} · {utc(result["observed"])} · {credit}</p><h1>{title}</h1>
<section class="lead"><b>{escape(summary)}</b>{gap_html}</section><p>Solana 대상 민트 <code>{escape(result["mint"])}</code></p>
<p>첫 페이지 {result["returned"]}행 · 적격 {result["eligible"]}개{ratio}{gap}</p><h2>관측 당시 풀과 체결</h2>
<div class="pools">{"".join(rows)}</div>{tx_note}<h2>요청별 수집 기록</h2><p>당시 원응답은 수집한 바이트를 그대로 엽니다. 공개 API와 현재 풀 페이지의 값은 변할 수 있습니다.</p>
{"".join(sources)}<p>{credit}</p></main></html>""".encode()
