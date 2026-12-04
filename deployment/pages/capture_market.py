"""Record key-free, publicly obtainable CoinGecko mint quotes and their original bytes."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import server

OUT = ROOT / "static/market-reference"


def instant():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def store(body):
    filename = sha256(body).hexdigest() + ".json"
    file = OUT / filename
    if file.exists() and file.read_bytes() != body:
        raise ValueError("Conflicting immutable object")
    file.write_bytes(body)
    return filename


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records = {}
    for mint in sorted({case["mint"] for case in server.CASES.values()}):
        query = urlencode({"contract_addresses": mint, "vs_currencies": "usd",
                           "include_last_updated_at": "true"})
        url = "https://api.coingecko.com/api/v3/simple/token_price/solana?" + query
        req = Request(url, headers={"Accept": "application/json", "User-Agent": "PoolCitationDesk/1"})
        start = instant()
        try:
            with urlopen(req, timeout=12) as result:
                if result.geturl() != url:
                    raise ValueError("Unexpected provider redirect")
                body, status = result.read(), result.status
                server_date = result.headers.get("Date")
        except HTTPError as exc:
            raise SystemExit(f"CoinGecko HTTP {exc.code}. Previous manifest retained.") from None
        data = json.loads(body)
        if not isinstance(data, dict) or not isinstance(data.get(mint, {}), dict):
            raise ValueError("Unexpected CoinGecko response")
        receipt = {"source": url, "http": status, "startedAt": start, "observedAt": instant(),
                   "serverDate": server_date, "raw": store(body)}
        records[mint] = store(json.dumps(receipt, indent=2).encode())
        print(mint[:8], status, "listed" if mint in data else "unlisted")
    manifest = OUT / "manifest.json"
    staged = manifest.with_suffix(".new")
    staged.write_text(json.dumps(records, indent=2) + "\n")
    staged.replace(manifest)


if __name__ == "__main__":
    main()
