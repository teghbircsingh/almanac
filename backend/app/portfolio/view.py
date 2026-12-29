"""Everything the Portfolio page shows, worked out from the entries each time it opens."""

import sqlite3
from bisect import bisect_right
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction

from .. import market_hours, prices
from ..ingest.alpaca import last_finished_day
from . import store
from .ledger import Book, Entry, LedgerError, apart
from .returns import Point, ReturnError, days_between, growth, money_weighted, yearly

OLD_PRICE_DAYS = 7  # over a weekend and a holiday the last price still counts; longer is a gap
DIVIDEND_WAIT_DAYS = 75  # from the day a share goes without its dividend to the day it is paid


class Quotes:
    """Closing prices as traded, plus the ones you typed, for one share or fund."""

    def __init__(self, conn: sqlite3.Connection, security_id: int):
        self.history = prices.history(conn, security_id)
        self.own = {r["day"]: float(r["price"]) for r in conn.execute(
            "SELECT day, price FROM own_prices WHERE security_id = ?", (security_id,))}  # fmt: skip
        self.closes = {**self.own, **{d.day: d.close for d in self.history}}
        self.days = sorted(self.closes)

    def at(self, day: str) -> tuple[str, float] | None:
        """The last price on or before a day, however old."""
        i = bisect_right(self.days, day)
        return (self.days[i - 1], self.closes[self.days[i - 1]]) if i else None

    def fresh_at(self, day: str) -> float | None:
        found = self.at(day)
        return found[1] if found and apart(found[0], day) <= OLD_PRICE_DAYS else None

    def latest(self) -> dict | None:
        if not self.days:
            return None
        day = self.days[-1]
        downloaded = bool(self.history) and self.history[-1].day == day
        change = None
        if downloaded and len(self.history) > 1:  # split-adjusted, so a split is not a fall
            change = self.history[-1].split_adjusted / self.history[-2].split_adjusted - 1
        return {"value": self.closes[day], "day": day, "change": change,
                "source": "Alpaca, end of day" if downloaded else "Typed by you"}  # fmt: skip


def expected_day() -> str:
    """The latest finished trading day, whose prices should be available by now."""
    day = last_finished_day(datetime.now(UTC))
    while market_hours.session_hours(day) is None:
        day -= timedelta(days=1)
    return day.isoformat()


def performance(book: Book, quotes: dict[int, Quotes], tickers: dict[int, str]) -> dict:
    """Value day by day, and both returns or the reason there is none.

    `book` must not have been advanced yet.
    """
    nothing = {"days": [], "time": None, "money": None, "from": None, "to": None,
               "latest_day": None, "waiting": 0}  # fmt: skip

    def stop(reason: str) -> dict:
        return {**nothing, "time_missing": reason, "money_missing": reason}

    entries = sorted(book.entries, key=lambda e: e.day)
    if not any(e.kind == "buy" for e in entries):
        return stop("Nothing has been bought yet.")
    first = entries[0].day
    now = Book(book.entries, book.splits, book.tracks_cash).advance()
    if unpriced := [tickers[s] for s in now.held() if not quotes[s].days]:
        return stop(f"There are no prices yet for {', '.join(sorted(unpriced))}.")
    used = {e.security_id for e in entries if e.kind == "buy"}
    # Stop where every current holding still has a price.
    ends = [quotes[s].days[-1] for s in now.held()]
    end = min(ends) if ends else max([entries[-1].day, *(quotes[s].days[-1] for s in used
                                                         if quotes[s].days)])  # fmt: skip
    if end < first:
        return stop("The newest price is older than your first entry. Get the latest prices.")
    grid = sorted({d for s in used for d in quotes[s].days if first <= d <= end} | {end})

    days, gaps, flows_done = [], [], 0
    for day in grid:
        book.advance(day)
        new = [float(a) for _, a in book.flows[flows_done:]]
        flows_done = len(book.flows)
        value: float | None = float(book.cash)
        exact = all(day in quotes[s].closes for s in book.held())
        for s in book.held():
            close = quotes[s].fresh_at(day)
            if close is None:
                gaps.append((tickers[s], day))
                value = None
                break
            value += float(book.shares(s)) * close
        days.append({
            "day": day, "value": value, "put_in": float(book.put_in()), "exact": exact,
            "in": sum(a for a in new if a > 0), "out": -sum(a for a in new if a < 0),
        })  # fmt: skip
    # "exact" says whether every holding had a price that very day, which risk figures need.
    result = {**nothing, "days": days, "to": end, "time_missing": None, "money_missing": None,
              "waiting": sum(e.day > end for e in entries)}  # fmt: skip

    if days[-1]["value"] is None:
        reason = f"There is no recent price for {gaps[-1][0]}."
        return {**result, "time_missing": reason, "money_missing": reason}
    try:
        flows = [(d, float(a)) for d, a in book.flows]
        total = money_weighted(flows, end, days[-1]["value"])
        start = min(d for d, _ in flows)
        length = days_between(start, end)
        result["money"] = {"total": total, "yearly": yearly(total, length), "from": start}
    except ReturnError as error:
        result["money_missing"] = str(error)

    if book.lowest_cash:
        day, cash = book.lowest_cash
        result["time_missing"] = (
            f"Cash falls to −${-float(cash):,.2f} on {day}, so a deposit is probably missing or "
            "dated too late. Add it, or turn off cash tracking for this portfolio."
        )
        return result
    # After the last day with a missing price, everything can be measured.
    after = max((i + 1 for i, d in enumerate(days) if d["value"] is None), default=0)
    usable = days[after:]
    if len(usable) < 2:
        result["time_missing"] = (
            f"This return needs a price for every day. {gaps[-1][0]} has none around {gaps[-1][1]}."
            if gaps else "At least two trading days are needed."
        )  # fmt: skip
        return result
    points = [Point(d["day"], d["value"], d["in"], d["out"]) for d in usable]
    if after:  # start from what the portfolio was worth on the first complete day
        points[0] = Point(points[0].day, points[0].value)
    try:
        levels = growth(points)
    except ReturnError as error:
        return {**result, "time_missing": str(error)}
    for d, level in zip(usable, levels, strict=True):
        d["growth"] = level
    start = usable[0]["day"]
    length = days_between(start, end)
    result["time"] = {"total": levels[-1] - 1, "yearly": yearly(levels[-1] - 1, length),
                      "from": start, "partial": f"{gaps[-1][0]} has no price before then."
                      if after else None}  # fmt: skip
    before, last = usable[-2], usable[-1]
    result["latest_day"] = {
        "day": last["day"], "change": last["value"] - before["value"] - last["in"] + last["out"],
        "percent": levels[-1] / levels[-2] - 1 if levels[-2] else None,
    }  # fmt: skip
    return result


def _shares_before(entries: list[Entry], splits: list, security_id: int, day: str) -> Fraction:
    """Shares held at the end of the day before."""
    mine = [
        e for e in entries if e.security_id == security_id and e.kind in ("buy", "sell", "split")
    ]
    before = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    return Book(mine, [s for s in splits if s.security_id == security_id]).advance(before).shares(
        security_id)  # fmt: skip


def notes(conn: sqlite3.Connection, rows: list, book: Book, quotes: dict[int, Quotes],
          tickers: dict[int, str]) -> list[dict]:  # fmt: skip
    """Things in the entries that deserve a second look."""
    found = []
    entries = book.entries
    for s in sorted({e.security_id for e in entries if e.kind == "buy"}):
        name = tickers[s]
        for split in (x for x in book.splits if x.security_id == s):
            if _shares_before(entries, book.splits, s, split.day) > 0:
                ratio = f"{split.ratio.numerator} for {split.ratio.denominator}"
                found.append({"tone": "info", "text": f"{name} split {ratio} on {split.day}. Your "
                              "shares were adjusted, so do not enter it yourself."})  # fmt: skip
        paid = sorted(e.day for e in entries if e.security_id == s and e.kind == "dividend")
        missing, total = 0, Fraction(0)
        for r in conn.execute(
            "SELECT effective_on, cash_amount FROM corporate_actions WHERE security_id = ? AND "
            "kind = 'cash_dividend' AND source_id = 'alpaca' AND detail IS NOT 'Special' "
            "ORDER BY effective_on", (s,),
        ):  # fmt: skip
            day = r["effective_on"]
            held = _shares_before(entries, book.splits, s, day)
            if held <= 0:
                continue
            match = next(
                (p for p in paid if day <= p and apart(day, p) <= DIVIDEND_WAIT_DAYS), None
            )
            if match:
                paid.remove(match)
            elif apart(day, date.today().isoformat()) > DIVIDEND_WAIT_DAYS:
                missing += 1
                total += held * Fraction(r["cash_amount"])
        if missing:
            found.append({"tone": "warn", "text": f"{name} paid {missing} "
                          f"dividend{'s' if missing > 1 else ''} while you held it that you have "
                          f"not entered, about ${float(total):,.2f} before tax. Without them your "
                          "return looks too low."})  # fmt: skip
        ranges = {r["day"]: (r["low"], r["high"]) for r in conn.execute(
            "SELECT day, low, high FROM prices_daily WHERE security_id = ? AND source_id = "
            "'alpaca' AND low IS NOT NULL", (s,))}  # fmt: skip
        for row in rows:
            if row["security_id"] != s or not row["price"] or row["day"] not in ranges:
                continue
            low, high = ranges[row["day"]]
            if not low * 0.9 <= float(row["price"]) <= high * 1.1:
                found.append({"tone": "warn", "text": f"Your price of ${float(row['price']):,.2f} "
                              f"for {name} on {row['day']} is far from that day's trading range, "
                              f"${low:,.2f} to ${high:,.2f}. Check the date. If the company split "
                              "its shares later, enter the shares and price from the day "
                              "itself."})  # fmt: skip
    return found


def _security(conn: sqlite3.Connection, security_id: int) -> sqlite3.Row:
    return conn.execute(
        "SELECT s.company_id, coalesce(c.name, s.name) AS name FROM securities s "
        "LEFT JOIN companies c ON c.id = s.company_id WHERE s.id = ?", (security_id,),
    ).fetchone()  # fmt: skip


def view(conn: sqlite3.Connection, portfolio_id: int) -> dict | None:
    portfolio = store.get(conn, portfolio_id)
    if portfolio is None:
        return None
    rows = store.rows(conn, portfolio_id)
    entries = [store.to_entry(r) for r in rows]
    base = {
        "portfolio": portfolio, "problem": None, "totals": None, "holdings": [], "sold": [],
        "performance": None, "notes": [], "expected_day": expected_day(),
        "imports": store.list_imports(conn, portfolio_id),
        "entries": [{k: r[k] for k in r.keys() if k != "security_id"} for r in reversed(rows)],
    }  # fmt: skip
    try:
        now = store.book(conn, portfolio, entries).advance()
    except LedgerError as error:
        return {**base, "problem": f"{error} Correct the entries to see your figures again."}

    tickers = {r["security_id"]: r["ticker"] for r in rows if r["security_id"] is not None}
    quotes = {s: Quotes(conn, s) for s in tickers}
    holdings = []
    for s in now.held():
        shares, cost = now.shares(s), now.cost(s)
        quote = quotes[s].latest()
        value = float(shares) * quote["value"] if quote else None
        about = _security(conn, s)
        holdings.append({
            "security_id": s, "ticker": tickers[s], "name": about["name"],
            "company_id": about["company_id"], "shares": float(shares), "cost": float(cost),
            "average_cost": float(cost / shares), "price": quote, "value": value,
            "gain": None if value is None else value - float(cost),
            "gain_percent": None if value is None or not cost else value / float(cost) - 1,
            "old_price": bool(quote) and quote["day"] < base["expected_day"],
            "dividends": float(now.income[s].dividends), "realized": float(now.income[s].realized),
            "own_price_days": sorted(quotes[s].own, reverse=True),
            "lots": [{"day": lot.day, "shares": float(lot.shares), "cost": float(lot.cost)}
                     for lot in now.lots[s]],
        })  # fmt: skip
    missing = [h["ticker"] for h in holdings if h["value"] is None]
    cash = float(now.cash)
    known = sum(h["value"] for h in holdings if h["value"] is not None) + cash
    value = None if missing else known
    for h in holdings:
        h["weight"] = h["value"] / value if value and value > 0 and h["value"] is not None else None
    holdings.sort(key=lambda h: (h["value"] is None, -(h["value"] or 0), h["ticker"]))
    flows = [float(a) for _, a in now.flows]
    put_in = float(now.put_in())
    totals = {
        "value": value, "known_value": known, "missing": missing,
        "cash": cash if portfolio["tracks_cash"] else None,
        "money_in": sum(f for f in flows if f > 0), "money_out": -sum(f for f in flows if f < 0),
        "put_in": put_in, "cost": sum(h["cost"] for h in holdings),
        "unrealized": None if missing else sum(h["gain"] for h in holdings),
        "realized": float(sum(i.realized for i in now.income.values())),
        "dividends": float(sum(i.dividends for i in now.income.values())),
        "interest": float(now.interest), "fees": float(now.fees),
        "trade_fees": float(now.trade_fees),
        "gain": None if value is None else value - put_in,
    }  # fmt: skip
    sold = [{"ticker": tickers[s], "name": _security(conn, s)["name"],
             "realized": float(i.realized), "dividends": float(i.dividends)}
            for s, i in now.income.items() if s is not None and s not in now.held()]  # fmt: skip
    return {
        **base, "totals": totals, "holdings": holdings, "sold": sold,
        "performance": performance(store.book(conn, portfolio, entries), quotes, tickers),
        "notes": notes(conn, rows, now, quotes, tickers),
    }  # fmt: skip
