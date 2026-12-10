"""Fetch primary 10-K documents, keyed by accession. Never substitute a different fiscal year."""

import gzip
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
YEARS = range(2020, 2025)
TICKERS = "AAPL MSFT NVDA AMZN GOOGL META TSLA INTC AMD QCOM TXN ADI MU AMAT LRCX KLAC ORCL ADBE CRM IBM CSCO HPQ DELL INTU NOW PANW CDNS SNPS PEP NFLX DIS NKE SBUX MCD COST WMT TGT HD LOW CAT".split()
UA = os.getenv("SEC_USER_AGENT")
lock = threading.Lock()
last = 0.0


def fetch(url):
    global last
    for attempt in range(5):
        with lock:
            time.sleep(max(0, 0.26 - (time.monotonic() - last)))
            last = time.monotonic()
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def collect(pair):
    ticker, cik = pair
    path = DATA / ticker
    path.mkdir(parents=True, exist_ok=True)
    subs = json.loads(fetch(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    rows = {}

    def scan(block):
        for i, form in enumerate(block["form"]):
            if form != "10-K":
                continue
            end = block["reportDate"][i]
            year = int(end[:4])
            if year not in YEARS and not (
                year == 2025 and end[5:7] in ("01", "02", "03")
            ):
                continue
            acc = block["accessionNumber"][i]
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-','')}/{block['primaryDocument'][i]}"
            file = path / (acc + ".htm.gz")
            if not file.exists():
                raw = fetch(url)
                if b"<html" not in raw[:4000].lower():
                    raise ValueError(url)
                tmp = file.with_suffix(".tmp")
                tmp.write_bytes(gzip.compress(raw, compresslevel=1, mtime=0))
                tmp.replace(file)
            import re

            fiscal = re.search(
                rb'name=["\x27]dei:DocumentFiscalYearFocus["\x27][^>]*>\s*(\d{4})',
                gzip.decompress(file.read_bytes()),
                re.I,
            )
            year = int(fiscal[1]) if fiscal else year
            if year not in YEARS or year in rows:
                continue
            rows[year] = dict(
                ticker=ticker,
                company=subs["name"],
                end=end,
                year=year,
                accession=acc,
                url=url,
                sha256=hashlib.sha256(gzip.decompress(file.read_bytes())).hexdigest(),
            )

    scan(subs["filings"]["recent"])
    for archive in subs["filings"]["files"]:
        if len(rows) == 5:
            break
        if archive["filingTo"] >= "2020" and archive["filingFrom"] < "2026":
            scan(
                json.loads(fetch("https://data.sec.gov/submissions/" + archive["name"]))
            )
    print(ticker, len(rows), flush=True)
    return list(rows.values())


def main():
    if not UA:
        raise SystemExit("Set SEC_USER_AGENT to your project name and contact email.")
    listing = json.loads(fetch("https://www.sec.gov/files/company_tickers.json"))
    mapping = {r["ticker"]: r["cik_str"] for r in listing.values()}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = [
            row
            for group in pool.map(collect, [(t, mapping[t]) for t in TICKERS])
            for row in group
        ]
    (DATA / "manifest.json").write_text(
        json.dumps(sorted(rows, key=lambda x: (x["ticker"], x["year"])), indent=2)
    )
    assert len(rows) == 200, f"Only {len(rows)} primary reports found"


if __name__ == "__main__":
    main()
