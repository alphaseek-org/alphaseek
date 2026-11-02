"""FRED series for the usa-macro skill, run in the Flame sandbox (standard library only).

The crawler cannot read FRED's CSV, so this fetches it: `fred_series.py IDS... --as-of YYYY-MM-DD [--last 6]`
prints the last observations on or before the date, with the series' own publisher named in the skill. FRED serves the
current vintage: a value that has since been revised is not the value first published, so label it `revised`.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
import time
import urllib.request

# series id -> (what it is, publisher)
SERIES = {
    "DFF": ("effective federal funds rate, daily, percent", "Board of Governors of the Federal Reserve System"),
    "DGS10": (
        "10-year Treasury constant maturity, daily, percent",
        "Board of Governors of the Federal Reserve System (H.15)",
    ),
    "DGS2": (
        "2-year Treasury constant maturity, daily, percent",
        "Board of Governors of the Federal Reserve System (H.15)",
    ),
    "DTWEXBGS": ("nominal broad US dollar index, daily", "Board of Governors of the Federal Reserve System"),
    "GDPC1": ("real GDP, quarterly, billions of chained 2017 dollars, SAAR", "U.S. Bureau of Economic Analysis"),
    "CPIAUCSL": ("CPI all urban consumers, monthly, index 1982-84=100, SA", "U.S. Bureau of Labor Statistics"),
    "PCEPILFE": ("core PCE price index, monthly, SA", "U.S. Bureau of Economic Analysis"),
    "UNRATE": ("unemployment rate, monthly, percent, SA", "U.S. Bureau of Labor Statistics"),
    "PAYEMS": ("nonfarm payrolls, monthly, thousands, SA", "U.S. Bureau of Labor Statistics"),
    "INDPRO": ("industrial production index, monthly, SA", "Board of Governors of the Federal Reserve System"),
}


def observations(text: str, as_of: str, last: int) -> list[tuple[str, str]]:
    """The last `last` non-empty observations dated on or before as_of."""
    rows = [
        (r[0], r[1])
        for r in list(csv.reader(io.StringIO(text)))[1:]
        if len(r) >= 2 and r[1] not in ("", ".") and r[0] <= as_of
    ]
    return rows[-last:]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="fred_series")
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--last", type=int, default=6)
    args = parser.parse_args(argv)
    for series in args.ids:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd=2020-01-01&coed={args.as_of}"
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "AlphaSeek research"}), timeout=40
        ) as response:
            rows = observations(response.read().decode(), args.as_of, args.last)
        what, publisher = SERIES.get(series, ("", ""))
        print(f"{series} | {what} | publisher: {publisher} | source: {url}")
        for date, value in rows:
            print(f"  {date} {value}")
        time.sleep(0.5)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
