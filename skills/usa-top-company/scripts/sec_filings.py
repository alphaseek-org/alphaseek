"""SEC EDGAR filings and facts for the usa-top-company skill, run in the Flame sandbox (standard library only).

The crawler cannot read sec.gov, which refuses requests without a declared contact, so this script fetches it.
Set the contact with the environment variable ALPHASEEK_SUPPORT_EMAIL (an email address; the chart passes it
from `support.email`). SEC's fair-access policy allows at most 10 requests a second; the script stays well under it.

    filings TICKER... --as-of YYYY-MM-DD [--forms 10-K,10-Q,8-K] [--n 3]   latest filings filed on or before the date
    facts TICKER... --as-of YYYY-MM-DD [--n 4]                              capex and revenue as XBRL reports them
    excerpt URL --terms a,b [--width 350] [--max 8]                         passages of a filing around the terms
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.request

CONCEPTS = {
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"),
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"),
}


def user_agent() -> str:
    contact = os.environ.get("ALPHASEEK_SUPPORT_EMAIL", "").strip()
    if "@" not in contact:
        sys.exit(
            "SEC refuses requests without a contact: set ALPHASEEK_SUPPORT_EMAIL to an email address (chart value support.email)"
        )
    return f"AlphaSeek research {contact}"


def get(url: str, as_json: bool = True):
    time.sleep(0.2)
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=40) as response:
        body = response.read()
    return json.loads(body) if as_json else body.decode("utf-8", "replace")


def cik_of(ticker: str, table: dict) -> int:
    for row in table.values():
        if row["ticker"].upper() == ticker.upper():
            return int(row["cik_str"])
    raise ValueError(f"no CIK for {ticker}")


def latest_filings(submissions: dict, as_of: str, forms: tuple[str, ...], n: int) -> list[dict]:
    """The n most recent filings of the given forms filed on or before as_of, newest first."""
    recent = submissions["filings"]["recent"]
    rows = []
    for i, form in enumerate(recent["form"]):
        filed = recent["filingDate"][i]
        if form in forms and filed <= as_of:
            accession = recent["accessionNumber"][i]
            rows.append(
                {
                    "form": form,
                    "filed": filed,
                    "period": recent["reportDate"][i],
                    "url": f"https://www.sec.gov/Archives/edgar/data/{int(submissions['cik'])}/{accession.replace('-', '')}/{recent['primaryDocument'][i]}",
                }
            )
    return sorted(rows, key=lambda r: r["filed"], reverse=True)[:n]


def pick_facts(concept: dict, as_of: str, n: int) -> list[dict]:
    """The latest n observations filed on or before as_of, one per reporting period and duration, newest first."""
    seen, out = set(), []
    for fact in sorted(concept["units"]["USD"], key=lambda f: (f["end"], f["filed"]), reverse=True):
        if fact["filed"] > as_of or (fact["end"], fact.get("start")) in seen:
            continue
        seen.add((fact["end"], fact.get("start")))
        out.append({k: fact.get(k) for k in ("start", "end", "val", "form", "fy", "fp", "filed")})
        if len(out) == n:
            break
    return out


def strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text))


def excerpts(text: str, terms: list[str], width: int, limit: int) -> list[str]:
    """Passages around the terms, in document order, without overlapping."""
    spans = sorted((m.start(), m.end()) for t in terms for m in re.finditer(re.escape(t), text, re.IGNORECASE))
    out, last = [], -1
    for start, end in spans:
        if start < last:
            continue
        out.append(text[max(0, start - width) : end + width])
        last = end + width
        if len(out) == limit:
            break
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sec_filings")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("filings", "facts"):
        p = sub.add_parser(name)
        p.add_argument("tickers", nargs="+")
        p.add_argument("--as-of", required=True)
        p.add_argument("--forms", default="10-K,10-Q,8-K")
        p.add_argument("--n", type=int, default=3 if name == "filings" else 4)
    p = sub.add_parser("excerpt")
    p.add_argument("url")
    p.add_argument("--terms", required=True)
    p.add_argument("--width", type=int, default=350)
    p.add_argument("--max", type=int, default=8)
    args = parser.parse_args(argv)
    if args.cmd == "excerpt":
        if not args.url.startswith("https://www.sec.gov/"):
            sys.exit("only https://www.sec.gov/ URLs")
        for passage in excerpts(strip_html(get(args.url, as_json=False)), args.terms.split(","), args.width, args.max):
            print("...", passage, "...\n")
        return 0
    table = get("https://www.sec.gov/files/company_tickers.json")
    for ticker in args.tickers:
        cik = cik_of(ticker, table)
        if args.cmd == "filings":
            for row in latest_filings(
                get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"),
                args.as_of,
                tuple(args.forms.split(",")),
                args.n,
            ):
                print(ticker, json.dumps(row))
        else:
            for kind, names in CONCEPTS.items():
                for name in names:
                    try:
                        data = get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{name}.json")
                    except Exception:
                        continue
                    for fact in pick_facts(data, args.as_of, args.n):
                        print(ticker, kind, name, json.dumps(fact))
                    break
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
