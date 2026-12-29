"""Daily prices, splits and dividends from Alpaca's market data service.

Only the market data host is used, which can read prices but cannot reach an account.
Prices are stored exactly as traded; `app/prices.py` works out adjusted ones.
"""

import sqlite3
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from .. import db, keychain, storage
from ..config import Config
from .client import (
    ALPACA,
    MB,
    UP_TO_DATE,
    NoDataError,
    SourceError,
    get_json,
    is_fresh,
    record_fetch,
    run_job,
)

NEW_YORK = ZoneInfo("America/New_York")
BASE = "https://data.alpaca.markets"
FIRST_DAY = "2016-01-01"  # the free plan has nothing earlier
PRICE_AGE = timedelta(hours=6)
MAX_PAGES = 50
KEY_ID, SECRET = "alpaca-key-id", "alpaca-secret"
NO_KEYS = "Prices need a free Alpaca account. Add its two keys in Settings."
BAD_KEYS = "Alpaca did not accept the saved keys. Check them in Settings, or create new ones."
# Our kind for each of Alpaca's event lists.
EVENTS = {
    "forward_splits": "split",
    "reverse_splits": "split",
    "stock_dividends": "split",
    "cash_dividends": "cash_dividend",
    "spin_offs": "spin_off",
}
EVENT_TYPES = "forward_split,reverse_split,stock_dividend,cash_dividend,spin_off"
MARKET_FUND = ("SPY", "SPDR S&P 500 ETF Trust")  # stands for the US market as a whole
_loading = threading.Lock()


def has_keys() -> bool:
    return bool(keychain.read(KEY_ID) and keychain.read(SECRET))


def _headers() -> dict[str, str]:
    key, secret = keychain.read(KEY_ID), keychain.read(SECRET)
    if not (key and secret):
        raise NoDataError(NO_KEYS)
    return {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}


def _pages(config: Config, path: str, query: dict, headers: dict[str, str]):
    """Every page of an answer. Stopping early would quietly lose days."""
    token = None
    for _ in range(MAX_PAGES):
        asked = {**query, **({"page_token": token} if token else {})}
        data, size = get_json(
            config,
            ALPACA,
            f"{BASE}{path}?{urlencode(asked)}",
            headers,
            expected_bytes=2 * MB,
            explain=lambda status: BAD_KEYS if status in (401, 403) else None,
        )
        yield data, size
        token = data.get("next_page_token")
        if not token:
            return
    raise SourceError("Alpaca sent more pages than expected, so nothing was saved.")


def last_finished_day(now: datetime) -> date:
    """Yesterday in New York: today's price is still moving, or not yet final."""
    return now.astimezone(NEW_YORK).date() - timedelta(days=1)


def check_keys(config: Config) -> None:
    """Ask for a few days of one well-known fund, to prove the keys work."""

    def work() -> tuple[None, str]:
        end = last_finished_day(datetime.now(UTC))
        query = {
            "symbols": "SPY",
            "timeframe": "1Day",
            "start": (end - timedelta(days=10)).isoformat(),
            "end": end.isoformat(),
            "feed": "sip",
        }
        bars = [b for data, _ in _pages(config, "/v2/stocks/bars", query, _headers())
                for b in data["bars"].get("SPY", [])]  # fmt: skip
        if not bars:
            raise SourceError("Alpaca accepted the keys but sent no prices.")
        return None, "Keys work."

    run_job(config, ALPACA, "alpaca-check", work)


def _bar_day(text: str) -> str:
    """Daily bars are stamped at midnight in New York, written in UTC."""
    return datetime.fromisoformat(text).astimezone(NEW_YORK).date().isoformat()


def _event(kind: str, group: str, e: dict) -> tuple[str, str | None, str | None, str | None]:
    """(day it takes effect, ratio "new:old", cash per share, detail)"""
    day = date.fromisoformat(e["ex_date"]).isoformat()
    if group == "stock_dividends":
        return day, f"{e['rate']}:1", None, "Paid in shares"
    if kind == "split":
        return day, f"{e['new_rate']}:{e['old_rate']}", None, None
    if kind == "cash_dividend":
        currency = e.get("currency") or "USD"
        detail = ", ".join(
            [*(["Special"] if e.get("special") else []), *([currency] if currency != "USD" else [])]
        )
        return day, None, str(e["rate"]), detail or None
    ratio = f"{e['new_rate']}:{e['source_rate']}"
    return day, ratio, None, f"Received shares of {e['new_symbol']}"


def _security(conn: sqlite3.Connection, company_id: int) -> tuple[int, str]:
    row = conn.execute(
        "SELECT security_id, ticker FROM ticker_history JOIN securities ON id = security_id "
        "WHERE company_id = ? AND valid_to IS NULL ORDER BY security_id LIMIT 1",
        (company_id,),
    ).fetchone()
    if row is None:
        raise NoDataError("This company has no current ticker, so it has no prices.")
    return row["security_id"], row["ticker"]


def market_fund(conn: sqlite3.Connection) -> int | None:
    """The fund belongs to no company, so it never shows up in lists of companies."""
    row = conn.execute(
        "SELECT id FROM securities WHERE company_id IS NULL AND kind = 'etf' AND name = ?",
        (MARKET_FUND[1],),
    ).fetchone()
    return row and row[0]


def market_security(conn: sqlite3.Connection) -> tuple[int, str]:
    security_id = (
        market_fund(conn)
        or conn.execute(
            "INSERT INTO securities (kind, name) VALUES ('etf', ?)", (MARKET_FUND[1],)
        ).lastrowid
    )
    return security_id, MARKET_FUND[0]


def load_prices(config: Config, company_id: int) -> None:
    _load(config, lambda conn: _security(conn, company_id), "")


def load_market(config: Config) -> None:
    """Prices of the market fund, to see what two shares have in common beyond the market."""
    _load(config, market_security, "#market")


def load_security(config: Config, security_id: int, ticker: str) -> None:
    """Prices of anything in a portfolio, such as a fund. Only the ticker is sent."""
    _load(config, lambda conn: (security_id, ticker), "")


def load_many(config: Config, wanted: dict[int, str]) -> tuple[int, list[str]]:
    """Several, by security id. One without prices is skipped; any other problem stops."""
    problems, loaded = [], 0
    for security_id, ticker in sorted(wanted.items(), key=lambda item: item[1]):
        try:
            load_security(config, security_id, ticker)
            loaded += 1
        except NoDataError as error:
            if str(error) == NO_KEYS:
                raise
            problems.append(f"{ticker}: {error}")
        except (SourceError, storage.StorageLimitError, keychain.KeychainError) as error:
            problems.append(f"Stopped at {ticker}: {error}")
            break
    return loaded, problems


def _load(
    config: Config, find: Callable[[sqlite3.Connection], tuple[int, str]], suffix: str
) -> None:
    def work() -> tuple[None, str]:
        with db.session(config.db_path) as conn:
            security_id, ticker = find(conn)
            marker = f"{BASE}/{ticker}{suffix}"
            if is_fresh(conn, marker, PRICE_AGE):
                return None, UP_TO_DATE
            newest = conn.execute(
                "SELECT max(day) FROM prices_daily WHERE security_id = ? AND source_id = 'alpaca'",
                (security_id,),
            ).fetchone()[0]
        headers = _headers()
        symbol = ticker.replace("-", ".")  # the SEC writes BRK-B, exchanges write BRK.B
        end = last_finished_day(datetime.now(UTC)).isoformat()
        start = FIRST_DAY
        if newest:  # re-read a week, in case a price was corrected
            start = (date.fromisoformat(newest) - timedelta(days=7)).isoformat()
        size, bars, events = 0, [], []
        try:
            query = {"symbols": symbol, "timeframe": "1Day", "start": start, "end": end,
                     "adjustment": "raw", "feed": "sip", "limit": 10000}  # fmt: skip
            for data, received in _pages(config, "/v2/stocks/bars", query, headers):
                size += received
                if data.get("currency", "USD") != "USD":
                    raise SourceError("Alpaca sent prices in an unexpected currency.")
                for b in data["bars"].get(symbol, []):
                    row = (b["o"], b["h"], b["l"], b["c"], b["v"])
                    if not (0 < b["l"] <= min(b["o"], b["c"]) <= max(b["o"], b["c"]) <= b["h"]):
                        raise SourceError("Alpaca sent an impossible price, so nothing was saved.")
                    bars.append((security_id, _bar_day(b["t"]), "alpaca", *row))
            query = {"symbols": symbol, "types": EVENT_TYPES, "start": FIRST_DAY, "end": end,
                     "limit": 1000}  # fmt: skip
            for data, received in _pages(config, "/v1/corporate-actions", query, headers):
                size += received
                for group, kind in EVENTS.items():
                    for e in data["corporate_actions"].get(group) or []:
                        # A spin-off also matches the new company's symbol; that is not its event.
                        if e.get("symbol", e.get("source_symbol")) == symbol:
                            day, ratio, cash, detail = _event(kind, group, e)
                            events.append(
                                (security_id, kind, day, ratio, cash, detail, "alpaca", e["id"])
                            )
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise SourceError("Alpaca changed the layout of its data.") from error
        if not bars and not newest:
            raise NoDataError(f"Alpaca has no prices for {ticker}.")
        with db.session(config.db_path) as conn:
            conn.executemany("INSERT OR REPLACE INTO prices_daily VALUES (?,?,?,?,?,?,?,?)", bars)
            conn.executemany(
                "INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, "
                "cash_amount, detail, source_id, external_id) VALUES (?,?,?,?,?,?,?,?) "
                "ON CONFLICT (source_id, external_id) DO UPDATE SET "
                "effective_on = excluded.effective_on, ratio = excluded.ratio, "
                "cash_amount = excluded.cash_amount, detail = excluded.detail",
                events,
            )
            record_fetch(conn, ALPACA, marker, size)
        return None, f"{ticker}: {len(bars)} days, {len(events)} splits, dividends or spin-offs."

    with _loading:
        run_job(config, ALPACA, "alpaca-prices", work)
