"""The cache: A-share securities, quotes and financials in SQLite, read as of a date.

Codes are written `300308.SZ`. A quote row is the day's close (or the latest price of a session still open, `final` 0);
a financial row is one reporting period with the date it was announced. A read `as_of` a date returns only what was
known by then: the latest quote day on or before it, and the financial periods announced on or before it.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS securities(
  code TEXT PRIMARY KEY, name TEXT, market TEXT, industry TEXT, industry_sw TEXT, listed TEXT, profile_at TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS quotes(
  code TEXT, date TEXT, close REAL, pe REAL, pb REAL, mktcap REAL, amount REAL, turnover REAL,
  final INTEGER, source TEXT, fetched_at TEXT, PRIMARY KEY(code, date));
CREATE INDEX IF NOT EXISTS quotes_date ON quotes(date, mktcap);
CREATE TABLE IF NOT EXISTS financials(
  code TEXT, period TEXT, notice_date TEXT, revenue REAL, net_profit REAL, roe REAL, gross_margin REAL,
  net_margin REAL, revenue_yoy REAL, net_profit_yoy REAL, liability_to_asset REAL, source TEXT, fetched_at TEXT,
  PRIMARY KEY(code, period));
CREATE TABLE IF NOT EXISTS log(at TEXT, what TEXT, ok INTEGER, detail TEXT);
CREATE TABLE IF NOT EXISTS history(code TEXT PRIMARY KEY, since TEXT, fetched_at TEXT);
"""
QUOTE_COLUMNS = ("code", "date", "close", "pe", "pb", "mktcap", "amount", "turnover", "final", "source", "fetched_at")
FINANCIAL_COLUMNS = (
    "code", "period", "notice_date", "revenue", "net_profit", "roe", "gross_margin", "net_margin",
    "revenue_yoy", "net_profit_yoy", "liability_to_asset", "source", "fetched_at",
)  # fmt: skip
SECURITY_COLUMNS = ("code", "name", "market", "industry", "industry_sw", "listed", "profile_at", "updated")


class Store:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(SCHEMA)

    def _rows(self, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, tuple(args))]

    def _upsert(self, table: str, columns: tuple[str, ...], rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        sql = f"INSERT OR REPLACE INTO {table}({','.join(columns)}) VALUES({','.join('?' * len(columns))})"
        with self._lock:
            self._db.executemany(sql, [tuple(r.get(c) for c in columns) for r in rows])
            self._db.commit()
        return len(rows)

    def upsert_quotes(self, rows: list[dict[str, Any]]) -> int:
        """Store quotes, merging into a row of the same code and day: a column the new row does not have (a daily
        candle has no PE or market cap) keeps its stored value, so a backfill never wipes a richer row."""
        if not rows:
            return 0
        measures = ("close", "pe", "pb", "mktcap", "amount", "turnover")
        update = ", ".join(
            [f"{c}=COALESCE(excluded.{c}, {c})" for c in measures]
            + ["final=excluded.final", "source=excluded.source", "fetched_at=excluded.fetched_at"]
        )
        sql = f"INSERT INTO quotes({','.join(QUOTE_COLUMNS)}) VALUES({','.join('?' * len(QUOTE_COLUMNS))}) ON CONFLICT(code, date) DO UPDATE SET {update}"
        with self._lock:
            self._db.executemany(sql, [tuple(r.get(c) for c in QUOTE_COLUMNS) for r in rows])
            self._db.commit()
        return len(rows)

    def upsert_financials(self, rows: list[dict[str, Any]]) -> int:
        return self._upsert("financials", FINANCIAL_COLUMNS, rows)

    def upsert_securities(self, rows: list[dict[str, Any]]) -> int:
        """Names and markets from a listing; a row without industry keeps the industry already stored."""
        with self._lock:
            for r in rows:
                self._db.execute(
                    "INSERT INTO securities(code, name, market, updated) VALUES(?,?,?,?) "
                    "ON CONFLICT(code) DO UPDATE SET name=excluded.name, market=excluded.market, updated=excluded.updated",
                    (r["code"], r.get("name"), r.get("market"), r.get("updated")),
                )
            self._db.commit()
        return len(rows)

    def set_profiles(self, rows: list[dict[str, Any]]) -> int:
        with self._lock:
            for r in rows:
                self._db.execute(
                    "INSERT INTO securities(code, name, industry, industry_sw, listed, profile_at, updated) "
                    "VALUES(?,?,?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET industry=excluded.industry, "
                    "industry_sw=excluded.industry_sw, listed=excluded.listed, profile_at=excluded.profile_at",
                    (
                        r["code"],
                        r.get("name"),
                        r.get("industry"),
                        r.get("industry_sw"),
                        r.get("listed"),
                        r["profile_at"],
                        r["profile_at"],
                    ),
                )
            self._db.commit()
        return len(rows)

    def codes_without_profile(self, codes: list[str], not_after: str) -> list[str]:
        """Of the codes, those with no profile or one fetched before `not_after`."""
        have = (
            {
                r["code"]
                for r in self._rows(
                    f"SELECT code FROM securities WHERE profile_at >= ? AND code IN ({','.join('?' * len(codes))})",
                    [not_after, *codes],
                )
            }
            if codes
            else set()
        )
        return [c for c in codes if c not in have]

    def quote_day(self, as_of: str | None) -> dict[str, Any] | None:
        """The latest day with quotes on or before as_of, and whether its quotes are final."""
        rows = self._rows(
            "SELECT date, MIN(final) AS final, COUNT(*) AS n FROM quotes WHERE date <= ? AND mktcap IS NOT NULL "
            "GROUP BY date ORDER BY date DESC LIMIT 1",
            [as_of or "9999-12-31"],
        )
        return rows[0] if rows else None

    def universe(
        self, as_of: str | None, top_x: int, industries: list[str] | None, max_price: float | None = None
    ) -> dict[str, Any]:
        day = self.quote_day(as_of)
        if day is None:
            return {"quote_date": None, "final": None, "rows": []}
        # a price cap is applied before the top_x cut: the universe is the largest names a buyer can afford
        cap, args = (" AND q.close IS NOT NULL AND q.close <= ?", [max_price]) if max_price is not None else ("", [])
        rows = self._rows(
            "SELECT q.code, s.name, s.market, s.industry, s.industry_sw, s.listed, q.close, q.pe, q.pb, q.mktcap, "
            "q.amount, q.turnover FROM quotes q JOIN securities s ON s.code = q.code "
            f"WHERE q.date = ? AND q.mktcap IS NOT NULL{cap} ORDER BY q.mktcap DESC",
            [day["date"], *args],
        )
        if industries:
            rows = [
                r for r in rows if any(k in (r["industry"] or "") or k in (r["industry_sw"] or "") for k in industries)
            ]
        return {"quote_date": day["date"], "final": bool(day["final"]), "rows": rows[:top_x]}

    def quotes(self, codes: list[str], as_of: str | None) -> list[dict[str, Any]]:
        out = []
        for code in codes:
            rows = self._rows(
                "SELECT * FROM quotes WHERE code = ? AND date <= ? ORDER BY date DESC LIMIT 1",
                [code, as_of or "9999-12-31"],
            )
            out.append(rows[0] if rows else {"code": code, "date": None})
        return out

    def financials(self, codes: list[str], as_of: str | None, periods: int) -> dict[str, list[dict[str, Any]]]:
        return {
            code: self._rows(
                "SELECT * FROM financials WHERE code = ? AND notice_date <= ? ORDER BY period DESC LIMIT ?",
                [code, as_of or "9999-12-31", periods],
            )
            for code in codes
        }

    def prune(self, since_day: str, since_period: str) -> dict[str, int]:
        """Drop quotes older than `since_day`, financial periods older than `since_period` and history marks that start
        before `since_day`: the cache keeps a window, not everything that was ever downloaded."""
        with self._lock:
            quotes = self._db.execute("DELETE FROM quotes WHERE date < ?", (since_day,)).rowcount
            financials = self._db.execute("DELETE FROM financials WHERE period < ?", (since_period,)).rowcount
            self._db.commit()
        return {"quotes": quotes, "financials": financials}

    def period_rows(self, period: str) -> int:
        return self._rows("SELECT COUNT(*) AS n FROM financials WHERE period = ?", [period])[0]["n"]

    def set_history(self, code: str, since: str, at: str) -> None:
        """Record that the valuation history of the code from `since` on was downloaded at `at`."""
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO history VALUES(?,?,?)", (code, since, at))
            self._db.commit()

    def history_needed(self, codes: list[str], since: str, window: int, covered: float, today: str) -> list[str]:
        """Codes whose valuation history from `since` on is not in the cache: never downloaded, or downloaded for a
        shorter window, or with fewer than `covered` of the window's days since (a day the daily refresh missed), the last
        only when it was not already downloaded today (a suspended name has days no history can fill)."""
        if not codes:
            return []
        marks = ",".join("?" * len(codes))
        known = {r["code"]: r for r in self._rows(f"SELECT * FROM history WHERE code IN ({marks})", codes)}
        counts = {
            r["code"]: r["n"]
            for r in self._rows(
                f"SELECT code, COUNT(*) AS n FROM quotes WHERE date >= ? AND code IN ({marks}) GROUP BY code",
                [since, *codes],
            )
        }
        need = []
        for code in codes:
            mark = known.get(code)
            if mark is None or mark["since"] > since:
                need.append(code)
            elif counts.get(code, 0) < covered * window and not mark["fetched_at"].startswith(today):
                need.append(code)
        return need

    def last_refresh(self) -> dict[str, Any] | None:
        """The newest refresh log entry: when, whether it was ok, and its detail (empty when it cannot be read)."""
        rows = self._rows("SELECT at, ok, detail FROM log WHERE what = 'refresh' ORDER BY at DESC LIMIT 1")
        if not rows:
            return None
        try:
            detail = json.loads(rows[0]["detail"])
        except ValueError:
            detail = {}
        return {"at": rows[0]["at"], "ok": bool(rows[0]["ok"]), "detail": detail if isinstance(detail, dict) else {}}

    def log(self, at: str, what: str, ok: bool, detail: Any) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO log VALUES(?,?,?,?)", (at, what, int(ok), json.dumps(detail, ensure_ascii=False)[:1000])
            )
            self._db.commit()

    def status(self) -> dict[str, Any]:
        counts = {
            t: self._rows(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in ("securities", "quotes", "financials")
        }
        days = self._rows(
            "SELECT date, MIN(final) AS final, COUNT(*) AS n FROM quotes GROUP BY date ORDER BY date DESC LIMIT 5"
        )
        return {
            "counts": counts,
            "with_industry": self._rows(
                "SELECT COUNT(*) AS n FROM securities WHERE industry IS NOT NULL OR industry_sw IS NOT NULL"
            )[0]["n"],
            "latest_quote_days": days,
            "latest_notice_date": self._rows("SELECT MAX(notice_date) AS d FROM financials")[0]["d"],
            "recent_refreshes": self._rows("SELECT at, what, ok, detail FROM log ORDER BY at DESC LIMIT 8"),
        }
