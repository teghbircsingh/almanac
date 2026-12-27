"""Finding a company, and the figures at the top of its page."""

import sqlite3
from datetime import date

from . import prices
from .connections import key_for_cik
from .fundamentals.metrics import is_financial, metrics
from .fundamentals.statements import statements

STALE_SHARES_DAYS = 200


def search(conn: sqlite3.Connection, text: str, limit: int = 20) -> list[dict]:
    """Best match first: exact ticker, ticker start, name start, then anywhere in the name.

    One result per company: many also list preferred shares and notes.
    """
    wanted = " ".join(text.split())
    if not wanted:
        return []
    safe = wanted.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    ticker = safe.replace(".", "-").replace(" ", "-")
    rows = conn.execute(
        """
        SELECT ticker, sec_listings.name, sec_listings.exchange, sec_listings.cik,
            companies.id AS company_id,
            CASE WHEN ticker = :exact COLLATE NOCASE THEN 0
                 WHEN sec_listings.name LIKE :safe || '%' ESCAPE '\\' THEN 1
                 WHEN ticker LIKE :ticker || '%' ESCAPE '\\' THEN 2
                 WHEN sec_listings.name LIKE '% ' || :safe || '%' ESCAPE '\\' THEN 3
                 ELSE 4 END AS rank
        FROM sec_listings LEFT JOIN companies ON companies.cik = sec_listings.cik
        WHERE ticker LIKE :ticker || '%' ESCAPE '\\'
           OR sec_listings.name LIKE '%' || :safe || '%' ESCAPE '\\'
        ORDER BY rank, company_id IS NULL, length(ticker), ticker LIMIT 200
        """,
        {
            "exact": wanted.replace(".", "-"),
            "ticker": ticker,
            "safe": safe,
        },
    )
    found: dict[int, dict] = {}
    for r in rows:
        keep = ("ticker", "name", "exchange", "cik", "company_id")
        found.setdefault(r["cik"], {k: r[k] for k in keep})
    return list(found.values())[:limit]


def main_security(conn: sqlite3.Connection, company_id: int) -> int | None:
    row = conn.execute(
        "SELECT security_id FROM ticker_history JOIN securities ON id = security_id "
        "WHERE company_id = ? AND valid_to IS NULL ORDER BY security_id LIMIT 1",
        (company_id,),
    ).fetchone()
    return row[0] if row else None


def price_history(conn: sqlite3.Connection, company_id: int) -> dict:
    security_id = main_security(conn, company_id)
    days = prices.history(conn, security_id) if security_id else []
    events = [] if security_id is None else conn.execute(
        "SELECT kind, effective_on, ratio, cash_amount, detail FROM corporate_actions "
        "WHERE security_id = ? ORDER BY effective_on DESC", (security_id,),
    ).fetchall()  # fmt: skip
    return {
        "source": "Alpaca", "currency": "USD", "freshness": "End of day",
        "days": [[d.day, d.close, d.split_adjusted, d.total_return] for d in days],
        "events": [dict(e) for e in events],
        "spin_offs": sum(e["kind"] == "spin_off" for e in events),
    }  # fmt: skip


def files_abroad(conn: sqlite3.Connection, company_id: int) -> bool:
    """Files a 20-F, so one US-traded share may stand for several ordinary shares."""
    return bool(conn.execute(
        "SELECT 1 FROM filings WHERE company_id = ? AND form LIKE '20-F%'", (company_id,)
    ).fetchone())  # fmt: skip


def newest_shares(*kinds: dict) -> tuple[dict, dict] | None:
    """(period, figure) for the latest diluted share count. Give quarterly statements first."""
    return next(((p, p["figures"]["shares_diluted"]) for result in kinds
                 for p in result["periods"] if "shares_diluted" in p["figures"]), None)  # fmt: skip


def market_cap(
    conn: sqlite3.Connection, company_id: int, last: dict | None, quarterly: dict, yearly: dict
) -> dict:
    """Closing price times diluted shares, or the reason we will not guess."""

    def missing(reason: str) -> dict:
        return {"value": None, "missing": reason, "notes": []}

    if not last:
        return missing("Prices have not been downloaded.")
    if files_abroad(conn, company_id):
        return missing(
            "Shares of foreign companies traded in the US often stand for several ordinary "
            "shares, or part of one. We do not have a source for that ratio yet."
        )
    found = newest_shares(quarterly, yearly)
    if not found:
        return missing("The SEC's data has no share count for the whole company.")
    if yearly["currency"] != "USD":
        return missing(f"The company reports in {yearly['currency']}, but prices are in USD.")
    period, shares = found
    notes = []
    if (
        date.fromisoformat(last["day"]) - date.fromisoformat(period["end"])
    ).days > STALE_SHARES_DAYS:
        notes.append("The share count is more than six months old.")
    return {
        "value": last["close"] * shares["value"], "missing": None, "notes": notes,
        "shares": shares["value"], "shares_period": period["label"],
        "shares_filed_on": shares["filed_on"], "shares_url": shares["url"],
    }  # fmt: skip


def last_price(days: list[list]) -> dict | None:
    if not days:
        return None
    last = {"day": days[-1][0], "close": days[-1][1], "change": None, "previous_day": None}
    if len(days) > 1:  # split-adjusted, so a split does not look like a fall
        last["change"] = days[-1][2] / days[-2][2] - 1
        last["previous_day"] = days[-2][0]
    return last


def overview(conn: sqlite3.Connection, company_id: int) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    ticker = conn.execute(
        "SELECT ticker, exchange FROM ticker_history JOIN securities ON id = security_id "
        "WHERE security_id = ? AND valid_to IS NULL", (main_security(conn, company_id),),
    ).fetchone()  # fmt: skip
    days = price_history(conn, company_id)["days"]
    last = last_price(days)
    yearly = statements(conn, company_id)
    return {
        "id": company_id, "name": company["name"], "cik": company["cik"],
        "ticker": ticker and ticker["ticker"], "exchange": ticker and ticker["exchange"],
        "industry": company["industry"], "is_financial": is_financial(company["sic_code"]),
        "facts_updated_at": company["facts_updated_at"], "currency": yearly["currency"],
        "price": last, "market_cap": market_cap(
            conn, company_id, last, statements(conn, company_id, "quarterly"), yearly
        ),
        "metrics": metrics(yearly["periods"], company["sic_code"]),
        "warnings": yearly["warnings"], "map_key": key_for_cik(conn, company["cik"]),
    }  # fmt: skip
