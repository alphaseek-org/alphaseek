"""arXiv volume and the most upvoted papers, for the industry-trend skill, run in the Flame sandbox (standard library only).

    counts --cat cs.AI [--months 12] --as-of YYYY-MM-DD     submissions per month in one category, from the arXiv API
    papers --month YYYY-MM [--n 15]                         the month's most upvoted papers on Hugging Face daily papers

arXiv asks for no more than one request every 3 seconds, so `counts` pauses between months; run one category per call
(about a minute). The counts are of submissions: they show attention, not quality or adoption.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from datetime import date, timedelta


def months_back(as_of: date, months: int) -> list[tuple[str, str]]:
    """(first, last) day of each of the `months` months ending with the month of as_of, oldest first; the last month ends at as_of."""
    spans, year, month = [], as_of.year, as_of.month
    for _ in range(months):
        first = date(year, month, 1)
        nxt = date(year + (month == 12), month % 12 + 1, 1)
        spans.append((first.isoformat(), min(nxt - timedelta(days=1), as_of).isoformat()))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return spans[::-1]


def total_results(xml: str) -> int:
    match = re.search(r"<opensearch:totalResults[^>]*>(\d+)<", xml)
    if not match:
        raise ValueError("no totalResults in the arXiv answer")
    return int(match.group(1))


def top_papers(rows: list[dict], n: int) -> list[dict]:
    ranked = sorted(rows, key=lambda r: r["paper"].get("upvotes") or 0, reverse=True)[:n]
    return [
        {
            "id": r["paper"]["id"],
            "title": r["paper"]["title"],
            "upvotes": r["paper"].get("upvotes") or 0,
            "published": (r.get("publishedAt") or "")[:10],
        }
        for r in ranked
    ]


def fetch(url: str) -> str:
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "AlphaSeek research"}), timeout=40
    ) as response:
        return response.read().decode("utf-8", "replace")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="arxiv_hf")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("counts")
    p.add_argument("--cat", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--months", type=int, default=12)
    p = sub.add_parser("papers")
    p.add_argument("--month", required=True)
    p.add_argument("--n", type=int, default=15)
    args = parser.parse_args(argv)
    if args.cmd == "counts":
        for first, last in months_back(date.fromisoformat(args.as_of), args.months):
            window = f"[{first.replace('-', '')}0000+TO+{last.replace('-', '')}2359]"
            url = f"https://export.arxiv.org/api/query?search_query=cat:{args.cat}+AND+submittedDate:{window}&max_results=1"
            print(args.cat, first[:7], total_results(fetch(url)), f"({first}..{last})", flush=True)
            time.sleep(3)
    else:
        rows = json.loads(fetch(f"https://huggingface.co/api/daily_papers?month={args.month}&limit=100"))
        for paper in top_papers(rows, args.n):
            print(json.dumps(paper, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
