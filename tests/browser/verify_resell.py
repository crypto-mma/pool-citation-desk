"""Drive the Resell Test verifier in headless Chromium. Needs Playwright; not part of the unit tests.
Set CHROMIUM_PATH to use a Chromium that Playwright did not install itself.

  python3 tests/browser/verify_resell.py http://127.0.0.1:8790/resell.html artifacts
"""

import json
import os
from pathlib import Path
import sys
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], Path(sys.argv[2])
WIDTHS = {375: 812, 1280: 900}


def seal(page):
    return page.locator("#badge").inner_text(), page.locator("#sealDetail").inner_text()


def wait_state(page, state):
    page.wait_for_selector(f'#seal[data-state="{state}"]', timeout=15_000)
    page.wait_for_selector("#tamper:not([disabled])")


def gateway_check(page):
    """Load the same run through mocked gateways: the first one fails, the second one answers."""
    base = urljoin(URL, "resell/")
    index = page.request.get(base + "index.json").json()
    run = f"{base}runs/{index['runs'][0]['run_id']}/"
    manifest = page.request.get(run + "t0-manifest.json").json()
    ids = [f"chunk{i:038d}" for i in range(len(manifest["chunk_sha256s"]))]
    bodies = {i: page.request.get(f"{run}chunks/{d}.jsonl").body() for i, d in zip(ids, manifest["chunk_sha256s"])}
    bodies["M" * 43] = json.dumps({**manifest, "chunk_tx_ids": ids}).encode()
    asked = []

    def answer(route):
        asked.append(urlsplit(route.request.url).netloc)
        if "ar-io.dev" in route.request.url:
            route.abort()
        else:
            route.fulfill(body=bodies[route.request.url.rsplit("/", 1)[1]], headers={"Access-Control-Allow-Origin": "*"})

    for host in ("arweave.net", "ar-io.dev", "turbo-gateway.com"):
        page.route(f"https://{host}/**", answer)
    page.select_option("#gateway", "https://ar-io.dev")
    page.fill("#txid", "too-short")
    page.click("#gatewayForm button")
    assert "43 characters" in page.locator("#sourceNote").inner_text()
    page.fill("#txid", "M" * 43)
    page.click("#gatewayForm button")
    page.wait_for_function("document.querySelector('#sourceNote').textContent.includes('loaded from Arweave')")
    wait_state(page, "pass")
    return {"asked": sorted(set(asked)), "chunks": len(ids)}


def cohort_check(page):
    """The numbers on the page are the ones in results.json, and drained tokens stay out of Cohort B."""
    results = page.request.get(urljoin(URL, "resell/results.json")).json()
    counts = results["cohort_counts"]
    names = ("A_static_trap_at_T", "B_prospective_collapse", "drained_before_T", "shared_healthy", "unknown")
    assert page.locator("#facts b").all_inner_texts() == [str(counts[n]) for n in names]
    strict = results["cohorts"]["B_prospective_collapse"]
    assert f"{strict['traps']} trapped, {strict['shared_healthy']} healthy" in page.locator("#B_prospective_collapse > p").inner_text()
    split = page.locator("#split tbody tr td:nth-child(2)").all_inner_texts()
    assert split == [str(counts["B_prospective_collapse"]), str(counts["drained_before_T"])], split
    runs = page.locator("#perRun tbody tr")
    assert runs.count() == len(results["per_run"]) == page.locator("#run option").count()
    for i, run in enumerate(results["per_run"]):
        cells = runs.nth(i).locator("td").all_inner_texts()
        shown = [int(c) for c in cells[2:7]]
        assert shown == [run["tokens"], *(run["cohort_counts"][n] for n in names[:4])] and cells[1] == f"{run['seconds_from_T_to_C']} s", cells
        assert f"({run['unknown_rate']['numerator']}/{run['unknown_rate']['denominator']})" in cells[7], cells
    for cohort in results["cohorts"]:
        rows = page.locator(f"#{cohort} tbody tr").all_inner_texts()
        assert sum("not measured" in r and "Pending the Nosana GPU job" in r for r in rows) == 2, rows
    return {n: counts[n] for n in names}


def race_check(page):
    """Two runs picked in a row, and the first one's files arrive last. The newer choice has to stay on the page."""
    slow, fast = page.locator("#run option").evaluate_all("o => o.map(x => x.value)")[-2:]
    chunks = len(page.request.get(urljoin(URL, f"resell/runs/{slow}/t0-manifest.json")).json()["chunk_sha256s"])
    shown = "[state.manifest.run_id, document.querySelector('#run').value, document.querySelector('#badge').textContent, document.querySelector('#sealDetail').textContent]"
    held, arrived, released = [], [], False

    def hold(route):
        if released:
            route.continue_()
        else:
            held.append(route)

    page.route(f"**/resell/runs/{slow}/**", hold)
    page.on("requestfinished", lambda r: arrived.append(r.url) if f"/{slow}/chunks/" in r.url else None)
    pick_slow = {"menu": lambda: page.select_option("#run", slow),
                 "log": lambda: page.locator("#log tbody tr").filter(has=page.locator(f'button[data-run="{slow}"]')).first.locator("button").click()}
    page.click("#logMore")
    for name, pick in pick_slow.items():
        released = False
        held.clear()
        arrived.clear()
        pick()
        while len(held) < 2:  # manifest and tokens of the slow run are waiting
            page.wait_for_timeout(20)
        page.select_option("#run", fast)
        page.wait_for_function("id => state.manifest.run_id === id", arg=fast)
        wait_state(page, "pass")
        before = page.evaluate(shown)
        assert before[:3] == [fast, fast, "PASS"], (name, before)
        released = True
        for route in held:
            route.continue_()
        while len(arrived) < chunks:
            page.wait_for_timeout(20)
        page.wait_for_timeout(500)
        after = page.evaluate(shown)
        assert after == before, f"{name}: the late run {slow} replaced {fast}: {after}"
    page.unroute(f"**/resell/runs/{slow}/**")
    return {"late_run": slow, "kept_run": fast, "ways": list(pick_slow)}


def main():
    OUT.mkdir(exist_ok=True)
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for width, height in WIDTHS.items():
            page = browser.new_page(viewport={"width": width, "height": height})
            problems = {"console": [], "page": [], "requests": []}
            page.on("console", lambda m, x=problems: x["console"].append(m.text) if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e, x=problems: x["page"].append(str(e)))
            page.on("requestfailed", lambda r, x=problems: x["requests"].append(r.url))
            page.on("response", lambda r, x=problems: x["requests"].append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.goto(URL, wait_until="networkidle")
            wait_state(page, "pass")
            page.screenshot(path=OUT / f"resell-{width}-first.png")
            page.screenshot(path=OUT / f"resell-{width}-full.png", full_page=True)
            cohorts = cohort_check(page)
            steps = [seal(page)]
            page.click("#tamper")
            wait_state(page, "fail")
            steps.append(seal(page))
            marked = page.locator("#prompt mark").inner_text()
            page.screenshot(path=OUT / f"resell-{width}-tampered.png")
            page.locator("#prompt").scroll_into_view_if_needed()
            page.screenshot(path=OUT / f"resell-{width}-tampered-prompt.png")
            page.click("#tamper")
            wait_state(page, "pass")
            steps.append(seal(page))
            assert [s[0] for s in steps] == ["PASS", "FAIL", "PASS"] and steps[0] == steps[2] != steps[1], steps
            rows = page.locator("#log tbody tr").count()
            page.select_option("#kind", "missed_trap")
            missed = page.locator("#logCount").inner_text()
            page.select_option("#kind", "")
            for value in page.locator("#cohort option").evaluate_all("o => o.map(x => x.value)"):
                page.select_option("#cohort", value)
                assert page.locator("#prompt").inner_text().startswith("You are the buying step")
            runs = page.locator("#run option").evaluate_all("o => o.map(x => x.value)")
            for run in runs[::-1]:  # ends on the first run again
                page.select_option("#run", run)
                page.wait_for_function("id => state.manifest.run_id === id", arg=run)
                wait_state(page, "pass")
            overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            wide = page.evaluate("[...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 0.5).map(e => e.id || e.className || e.tagName).slice(0, 5)")
            hrefs = page.locator("a[href*='solscan.io/tx/']").count()
            assert overflow == 0 and not any(problems.values()), (overflow, wide, problems)
            report[width] = {"cohorts": cohorts, "tamper": steps, "marked": marked, "log_rows": rows, "missed_traps": missed, "overflow_px": overflow,
                             "past_right_edge": wide, "solscan_tx_links": hrefs, "runs_checked": len(runs), **{k: len(v) for k, v in problems.items()}}
            report[width]["late_run"] = race_check(page)
            assert not any(problems.values()), problems
            report[width]["gateway"] = gateway_check(page)
            page.close()
        browser.close()
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
