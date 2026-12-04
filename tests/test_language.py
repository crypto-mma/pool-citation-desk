"""English-first language layer: same facts in both languages, English by default."""
import json
import re
import tempfile
import unittest
from html import escape
from pathlib import Path
from unittest.mock import patch

import analysis
import citation
import server

HANGUL = re.compile(r"[가-힣]")
# Numbers, UTC times and base58 addresses/signatures must survive translation unchanged.
FACTS = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC|[1-9A-HJ-NP-Za-km-z]{32,88}|\$?\d[\d,]*(?:\.\d+)?")


def facts(text):
    return sorted(FACTS.findall(text))


def main_row_without_name():
    address = server.CASES["BONK"]["addresses"][0]
    rows = json.loads((server.ROOT / "evidence/BONK/pools.json").read_bytes())["data"]
    row = next(r for r in rows if r["attributes"]["address"] == address)
    row["attributes"]["name"] = None
    return row


def call(app, path, query="", cookie=""):
    seen = {}

    def start(status, headers):
        seen["status"], seen["headers"] = status, dict(headers)

    body = b"".join(app({"REQUEST_METHOD": "GET", "PATH_INFO": path, "QUERY_STRING": query, "HTTP_COOKIE": cookie}, start))
    return seen["status"], body


class LanguageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name)
        self.enterContext(patch.object(server, "CAPTURES", self.store))

    def results(self):
        return [server.publish(server.saved(case)) for case in server.CASES] + [server.publish(server.archived_partial())]

    def test_english_is_the_default_page(self):
        page = server.route("/", "")[1].decode()
        self.assertIn('<html lang="en"', page)
        self.assertIn("<title data-t=\"docTitle\">Pool Citation Desk", page)
        self.assertIsNone(HANGUL.search(re.sub(r'title="한국어"', "", page)))
        for query, cookie, expected in [
            ("lang=ko", "", "ko"),
            ("", "pool_desk_lang=ko", "ko"),
            ("lang=en", "pool_desk_lang=ko", "en"),
            ("lang=fr", "", "en"),
            ("", "pool_desk_lang=xx; other=1", "en"),
        ]:
            page = server.route("/", query, cookie)[1].decode()
            self.assertIn(f'<html lang="{expected}"', page, (query, cookie))
        korean = server.route("/", "lang=ko")[1].decode()
        self.assertIn("풀 대조실", korean)
        self.assertIn('placeholder="제보받은 풀 주소를 입력하세요"', korean)

    def test_strings_have_the_same_keys_and_placeholders(self):
        words = server.strings()
        self.assertEqual(set(words["en"]), set(words["ko"]))
        for key, value in words["en"].items():
            self.assertIsNone(HANGUL.search(value), key)
            self.assertEqual(set(re.findall(r"\{\w+\}", value)), set(re.findall(r"\{\w+\}", words["ko"][key])), key)

    def test_both_languages_carry_the_same_facts(self):
        for result in self.results():
            en, ko = result["text"]["en"], result["text"]["ko"]
            self.assertEqual(facts(en["body"]), facts(ko["body"]), result["symbol"])
            self.assertEqual(len(en["limits"]), len(ko["limits"]))
            for a, b in zip(en["limits"], ko["limits"]):
                self.assertEqual(facts(a), facts(b))
            self.assertIsNone(HANGUL.search(en["body"] + en["verdict"]))
        samo = server.publish(server.saved("SAMO"))["text"]["en"]["body"]
        for fact in ("57.05", "$0.01506447", "0 trades", "2026-12-02 04:45:48 UTC", "GeckoTerminal"):
            self.assertIn(fact, samo)

    def test_one_evidence_page_holds_both_notices(self):
        for result in self.results():
            body = (self.store / (result["reportPath"].split("/")[-1] + ".html")).read_text()
            self.assertTrue(body.startswith('<!doctype html><html lang="en"'))
            for lang in ("en", "ko"):
                self.assertIn(escape(result["text"][lang]["body"]), body)
                self.assertIn(f'id="{lang}" lang="{lang}"', body)
            self.assertIn("#ko{display:none}", body)
            english = body[body.index('<div class="lang" id="en"'):]
            self.assertIsNone(HANGUL.search(english))
            self.assertIn('On-chain data provided by <a href="https://www.geckoterminal.com">GeckoTerminal</a>', body)
            self.assertNotIn("<script", body)

    def test_api_answers_in_the_requested_language_with_one_link(self):
        address = server.CASES["SAMO"]["addresses"][0]
        answers = {}
        for lang in ("", "en", "ko"):
            status, body, _ = server.route("/api/check", f"address={address}&mode=saved" + (f"&lang={lang}" if lang else ""))
            self.assertEqual(status, 200)
            answers[lang] = json.loads(body)
        self.assertEqual(answers[""]["notice"], answers["en"]["text"]["en"]["notice"])
        self.assertEqual(answers["ko"]["notice"], answers["ko"]["text"]["ko"]["notice"])
        self.assertEqual({a["reportPath"] for a in answers.values()}, {answers["en"]["reportPath"]})
        self.assertTrue(answers["en"]["reportPath"].startswith("reports/"))

    def test_every_error_message_exists_in_both_languages(self):
        for kind, messages in server.ERRORS.items():
            self.assertEqual(set(messages), {"en", "ko"}, kind)
            self.assertIsNone(HANGUL.search(messages["en"]), kind)
            self.assertIsNotNone(HANGUL.search(messages["ko"]), kind)
        for lang, expected in [("", "en"), ("ko", "ko")]:
            status, body, _ = server.route("/api/check", "address=nope&mode=saved" + (f"&lang={lang}" if lang else ""))
            data = json.loads(body)
            self.assertEqual((status, data["kind"]), (400, "invalid"))
            self.assertEqual(data["message"], server.ERRORS["invalid"][expected])
            self.assertEqual(data["messages"], server.ERRORS["invalid"])
        unlisted = json.loads(server.route("/api/check", "address=" + "2" * 44 + "&mode=saved")[1])
        self.assertEqual(unlisted["message"], server.ERRORS["unlisted"]["en"])

    def test_data_fallbacks_are_language_neutral(self):
        # Data code never emits Korean; only the translation tables do.
        self.assertIsNone(HANGUL.search((server.ROOT / "analysis.py").read_text()))
        row = main_row_without_name()
        address = row["attributes"]["address"]
        pool = analysis.pool(row, server.CASES["BONK"]["mint"], 1, "now")
        self.assertEqual(pool["name"], address[:4] + "…" + address[-4:])

    def test_records_say_saved_or_live(self):
        saved = server.saved("SAMO")
        self.assertEqual(citation.mode_name(saved, "en"), "Saved observation")
        archived = server.archived_partial()
        self.assertEqual(citation.mode_name(archived, "en"), "Saved observation of a past live read")
        self.assertEqual(citation.mode_name(dict(saved, mode="live"), "en"), "Live GeckoTerminal read")
        self.assertEqual(citation.mode_name(dict(saved, mode="live", provider="demo"), "en"), "Live CoinGecko Demo read")
        self.assertIn("saved observation of a past live read", server.publish(archived)["text"]["en"]["body"])

    def test_sub_path_uses_relative_links_only(self):
        app = server.mounted("/pool-citation-desk")
        status, page = call(app, "/pool-citation-desk/")
        self.assertTrue(status.startswith("200"))
        status, data = call(app, "/pool-citation-desk/api/check", "address=" + server.CASES["SAMO"]["addresses"][0] + "&mode=saved")
        report = json.loads(data)["reportPath"]
        status, evidence = call(app, "/pool-citation-desk/" + report)
        self.assertTrue(status.startswith("200"))
        raw_link = re.search(rb'href="\.\./observations/([0-9a-f]{64}\.json)"', evidence)
        self.assertTrue(call(app, "/pool-citation-desk/observations/" + raw_link[1].decode())[0].startswith("200"))
        for name in ("raw.html", "app.js", "raw.js"):
            self.assertTrue(call(app, "/pool-citation-desk/" + name)[0].startswith("200"), name)
        for body in (page, evidence, (server.ROOT / "static/raw.html").read_bytes()):
            self.assertIsNone(re.search(rb'(?:href|src)="/', body))
        script = (server.ROOT / "static/app.js").read_text() + (server.ROOT / "static/raw.js").read_text()
        self.assertNotRegex(script, r'(?:request|fetch)\("/')

    def test_hosting_hooks_are_wired(self):
        script = (server.ROOT / "static/app.js").read_text()
        self.assertIn("(window.poolDeskFetch ?? window.fetch)", script)
        self.assertEqual(len(re.findall(r"\brequest\(\"\./api/", script)), 2)
        self.assertNotRegex(script, r"\bfetch\(\"\./api/")
        self.assertIn('window.poolDeskHosting?.mode === "archive"', script)
        self.assertIn("window.poolDeskMarket", script)


if __name__ == "__main__":
    unittest.main()
