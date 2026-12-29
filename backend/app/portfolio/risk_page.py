"""Risk, exposure, stress tests and health of one portfolio, worked out each time they are asked."""

import sqlite3
from bisect import bisect_right
from collections import OrderedDict
from datetime import date, timedelta
from statistics import fmean

from .. import market_hours, outlook, prices
from ..companies import files_abroad
from ..compare.statistics import aligned_returns, correlation
from ..ingest.alpaca import MARKET_FUND, market_fund
from ..journal.thesis import holdings_check
from . import overlap_page, risk, store
from .health import NOT_COVERED, health, ratings_check, unusual_move, urgent_first
from .returns import ReturnError
from .sectors import SECTORS
from .sectors import sector as sector_of
from .stress import BETA_DAYS, FEWEST_DAYS, Asset, measure_beta, scenarios
from .view import view

COVERAGE = 0.95  # share of trading days that need a real price for every holding
MOST_COMPARED = 10  # holdings in the correlation table
CASH_RATE = "cash_rate"  # a setting, in percent a year
NO_FUND = f"Needs prices of {MARKET_FUND[0]}, the fund that stands for the market."


def cash_rate(conn: sqlite3.Connection) -> float | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (CASH_RATE,)).fetchone()
    return float(row["value"]) / 100 if row and row["value"] else None


def _sessions(start: str, end: str) -> int:
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return sum(market_hours.session_hours(first + timedelta(days=i)) is not None
               for i in range((last - first).days + 1))  # fmt: skip


def _figure(value=None, spread=None, missing=None, market=None) -> dict:
    return {"value": value, "range": spread, "missing": missing, "market": market}


def figures(performance: dict, fund: list[tuple[str, float]], rate: float | None) -> dict:
    """Largest fall, volatility, beta, Sharpe and Sortino, each with a value or a reason."""
    base = {"from": None, "to": None, "count": 0, "market_missing": None, "falls": [],
            "cash_rate": rate}  # fmt: skip
    names = ("fall", "volatility", "beta", "sharpe", "sortino")

    def stop(reason: str) -> dict:
        blank = {n: _figure(missing=reason) for n in names}
        blank["fall"] |= {"now": None, "from": None, "to": None, "recovered": None}
        return {**base, **blank}

    if performance["time_missing"]:
        return stop(performance["time_missing"])
    usable = [d for d in performance["days"] if "growth" in d]
    days, levels = [d["day"] for d in usable], [d["growth"] for d in usable]
    if min(levels) <= 0:
        return stop("The portfolio was worth nothing on some day, so its swings have no size.")
    down = risk.falls(days, levels)
    out = {**base, "from": days[0], "to": days[-1], "count": len(days),
           "falls": [{"day": d, "value": v} for d, v in zip(days, down["line"], strict=True)],
           "fall": {**_figure(down["depth"]), "now": down["now"], "from": down["from"],
                    "to": down["to"], "recovered": down["recovered"]}}  # fmt: skip

    # The market on the same days, so the two columns cover the same time.
    index = dict(fund)
    if not fund:
        out["market_missing"] = NO_FUND
    elif fund[0][0] > days[0] or fund[-1][0] < days[-1]:
        out["market_missing"] = (f"{MARKET_FUND[0]} has prices from {fund[0][0]} to {fund[-1][0]}, "
                                 "which does not cover the same time.")  # fmt: skip
    else:
        inside = [(d, p) for d, p in fund if days[0] <= d <= days[-1]]
        same = risk.falls([d for d, _ in inside], [p / inside[0][1] for _, p in inside])
        out["fall"]["market"] = same["depth"]

    # Weekdays, not our holiday calendar: it lists a few past days on which the market did trade.
    daily = [d for d in usable if date.fromisoformat(d["day"]).weekday() < 5]
    sessions = _sessions(days[0], days[-1])
    exact = sum(d["exact"] for d in daily)
    reason = None
    if len(daily) - 1 < FEWEST_DAYS:
        reason = f"Needs {FEWEST_DAYS} daily returns. So far: {max(len(daily) - 1, 0)}."
    elif exact < COVERAGE * sessions:
        reason = (f"Needs a price for every holding on nearly every trading day. That is so on "
                  f"{exact:,} of {sessions:,} days.")  # fmt: skip
    if reason:
        return out | {n: _figure(missing=reason) for n in names[1:]}

    moves = risk.changes([d["growth"] for d in daily])
    out["volatility"] = _figure(risk.volatility(moves))
    both = [] if out["market_missing"] else aligned_returns(
        [(d["day"], d["growth"]) for d in daily], [(d, index[d]) for d in index])  # fmt: skip
    mine, market = [r[1] for r in both], [r[2] for r in both]
    if len(both) >= FEWEST_DAYS and (slope := risk.beta(mine, market)):
        out["beta"] = _figure(slope[0], slope[1:], market=1.0)
        out["volatility"]["market"] = risk.volatility(market)
    else:
        out["beta"] = _figure(missing=out["market_missing"] or "Too few days shared with the fund.")
        market = []
    if rate is None:
        reason = "Needs the yearly interest rate on safe cash. Enter it below."
    elif len(moves) < risk.YEAR_OF_DAYS:
        reason = (f"Needs a year of daily returns, {risk.YEAR_OF_DAYS} days. There are "
                  f"{len(moves)}. Before that, luck decides it.")  # fmt: skip
    if reason:
        return out | {n: _figure(missing=reason) for n in names[3:]}
    ratio = risk.sharpe(moves, rate)
    theirs = risk.sharpe(market, rate) if market else None
    flat = "The value never moved."
    out["sharpe"] = (_figure(ratio[0], ratio[1:], market=theirs and theirs[0]) if ratio
                     else _figure(missing=flat))  # fmt: skip
    down_only = risk.sortino(moves, rate)
    out["sortino"] = (
        _figure(down_only, market=risk.sortino(market, rate) if market else None)
        if down_only is not None else _figure(missing="No day fell below the cash rate.")
    )  # fmt: skip
    return out


def comparison(performance: dict, flows: list[tuple[str, float]], lowest_cash,
               fund: list[tuple[str, float]], expected: str) -> dict:  # fmt: skip
    """The same money, on the same days, in the market fund."""
    to = fund[-1][0] if fund else None
    out = {"fund": {"ticker": MARKET_FUND[0], "name": MARKET_FUND[1], "to": to,
                    "behind": to is None or to < expected},
           "missing": None, "from": None, "to": None, "yours": None, "market": None,
           "growth": None, "days": []}  # fmt: skip

    def stop(reason: str) -> dict:
        return {**out, "missing": reason}

    if not fund:
        return stop(NO_FUND)
    if not performance["days"]:
        return stop(performance["time_missing"])
    if lowest_cash:
        return stop(performance["time_missing"])
    days = [d for d in performance["days"] if d["day"] <= to]
    while days and days[-1]["value"] is None:
        days.pop()
    if len(days) < 2:
        return stop("At least two trading days with prices of both are needed.")
    end = days[-1]["day"]
    try:
        other = risk.same_deposits([f for f in flows if f[0] <= end], fund,
                                   [d["day"] for d in days])  # fmt: skip
    except ReturnError as error:
        return stop(str(error))
    out |= {"from": days[0]["day"], "to": end, "yours": days[-1]["value"], "market": other[-1],
            "days": [{"day": d["day"], "value": d["value"], "fund": v, "put_in": d["put_in"]}
                     for d, v in zip(days, other, strict=True)]}  # fmt: skip
    # Both from the close of the first day, so neither side gets a head start.
    grown = [d for d in days if "growth" in d]
    names = [d for d, _ in fund]
    if len(grown) > 1 and grown[0]["growth"] > 0 and names[0] <= grown[0]["day"]:
        at = [fund[bisect_right(names, d["day"]) - 1][1] for d in (grown[0], grown[-1])]
        out["growth"] = {"from": grown[0]["day"],
                         "yours": grown[-1]["growth"] / grown[0]["growth"] - 1,
                         "market": at[1] / at[0] - 1}  # fmt: skip
    return out


def _company(conn: sqlite3.Connection, company_id: int | None) -> dict:
    if company_id is None:
        return {"sector": None, "industry": None, "abroad": None, "currency": None}
    row = conn.execute("SELECT sic_code, industry FROM companies WHERE id = ?",
                       (company_id,)).fetchone()  # fmt: skip
    money = conn.execute(
        "SELECT unit FROM facts JOIN concepts ON concepts.id = concept_id WHERE company_id = ? "
        "AND taxonomy IN ('us-gaap', 'ifrs-full') AND length(unit) = 3 GROUP BY unit "
        "ORDER BY count(*) DESC LIMIT 1", (company_id,),
    ).fetchone()  # fmt: skip
    return {"sector": sector_of(row["sic_code"]), "industry": row["industry"],
            "abroad": files_abroad(conn, company_id), "currency": money and money[0]}  # fmt: skip


def _groups(holdings: list[dict], key, unknown: str) -> list[dict]:
    """Largest first, with what is unknown last."""
    found: dict[str | None, dict] = {}
    for h in holdings:
        name = key(h)
        group = found.setdefault(name, {"name": name or unknown, "known": name is not None,
                                        "value": 0.0, "weight": 0.0, "holdings": []})  # fmt: skip
        group["value"] += h["value"]
        group["weight"] += h["weight"]
        group["holdings"].append({"ticker": h["ticker"], "weight": h["weight"],
                                  "industry": h["industry"]})  # fmt: skip
    return sorted(found.values(), key=lambda g: (not g["known"], -g["value"]))


def _together(assets: list[Asset]) -> dict:
    """Correlation of each pair over the latest shared year."""
    chosen = assets[:MOST_COMPARED]
    out = {"tickers": [a.ticker for a in chosen], "cells": [], "average": None, "missing": None,
           "closest": None, "left_out": len(assets) - len(chosen), "days": BETA_DAYS}  # fmt: skip
    pairs = {}
    for i, a in enumerate(chosen):
        for j in range(i):
            b = chosen[j]
            rows = aligned_returns(a.days, b.days, skip=a.spin_offs | b.spin_offs)[-BETA_DAYS:]
            if len(rows) >= FEWEST_DAYS:
                r = correlation([x[1] for x in rows], [x[2] for x in rows])
                if r is not None:
                    pairs[i, j] = r
    out["cells"] = [[1.0 if i == j else pairs.get((max(i, j), min(i, j)))
                     for j in range(len(chosen))] for i in range(len(chosen))]  # fmt: skip
    if len(chosen) < 2:
        out["missing"] = "Needs at least two holdings."
    elif not pairs:
        out["missing"] = f"Needs {FEWEST_DAYS} shared trading days with prices."
    else:
        out["average"] = fmean(pairs.values())
        (i, j), r = max(pairs.items(), key=lambda p: p[1])
        out["closest"] = {"a": chosen[j].ticker, "b": chosen[i].ticker, "value": r}
    return out


def _load(conn: sqlite3.Connection, portfolio_id: int):
    """The page's own view, plus what risk needs beside it. None when there is nothing to judge."""
    seen = view(conn, portfolio_id)
    if seen is None or seen["problem"] or not seen["entries"]:
        return None
    index = market_fund(conn)
    fund = [(d.day, d.total_return) for d in prices.history(conn, index)] if index else []
    holdings, assets, unusual = [], [], []
    for h in seen["holdings"]:
        h = {**h, **_company(conn, h["company_id"])}
        holdings.append(h)
        if h["value"] is None:
            continue
        history = prices.history(conn, h["security_id"])
        handed_out = frozenset(r[0] for r in conn.execute(
            "SELECT effective_on FROM corporate_actions WHERE kind = 'spin_off' "
            "AND security_id = ?", (h["security_id"],)))  # fmt: skip
        asset = Asset(h["security_id"], h["ticker"], h["value"], h["sector"],
                      [(d.day, d.total_return) for d in history], handed_out)  # fmt: skip
        measure_beta(asset, fund)
        assets.append(asset)
        if (found := unusual_move([d.split_adjusted for d in history])) and (
            history[-1].day not in handed_out
        ):
            unusual.append({"ticker": h["ticker"], "day": history[-1].day, "change": found[0],
                            "usual": found[1]})  # fmt: skip
    return seen, fund, holdings, assets, unusual


def risk_view(conn: sqlite3.Connection, portfolio_id: int) -> dict:
    loaded = _load(conn, portfolio_id)
    if loaded is None:
        return {"ready": False}
    seen, fund, holdings, assets, unusual = loaded
    portfolio, performance = seen["portfolio"], seen["performance"]
    entries = [store.to_entry(r) for r in store.rows(conn, portfolio_id)]
    book = store.book(conn, portfolio, entries).advance(performance["to"])
    flows = [(d, float(a)) for d, a in book.flows]
    measured = figures(performance, fund, cash_rate(conn))
    value, missing = seen["totals"]["value"], seen["totals"]["missing"]
    exposure, checks = None, []
    if missing:
        checks = health(holdings, {}, measured, missing, None, [])
    elif holdings and value and value > 0:
        cash = seen["totals"]["cash"]
        exposure = {
            "sectors": _groups(holdings, lambda h: h["sector"], "Not known"),
            "places": _groups(holdings, lambda h: None if h["abroad"] is None else
                              "Reports to the SEC as a foreign company" if h["abroad"]
                              else "Reports to the SEC as a US company", "Not known"),
            "currencies": _groups(holdings, lambda h: h["currency"], "Not known"),
            "cash": None if cash is None else {"value": cash, "weight": cash / value},
            "largest": [{"ticker": h["ticker"], "weight": h["weight"]} for h in holdings[:5]],
            "top_five": sum(h["weight"] for h in holdings[:5]),
            "equal_holdings": risk.equal_holdings([h["value"] for h in holdings]),
            "correlation": _together(assets),
        }  # fmt: skip
        checks = health(holdings, exposure, measured, [], cash and cash / value, unusual,
                        overlap_page.summary(overlap_page.look(conn, holdings)))  # fmt: skip
    if reasons := holdings_check(conn, holdings):
        checks = urgent_first([*checks, reasons])
    return {
        "ready": True, "figures": measured, "exposure": exposure, "health": checks,
        "not_covered": NOT_COVERED, "missing": missing,
        "comparison": comparison(performance, flows, book.lowest_cash, fund, seen["expected_day"]),
        "betas": [{"ticker": a.ticker, "value": a.beta, "range": a.beta_range,
                   "days": a.beta_days} for a in assets],
    }  # fmt: skip


def stress_view(conn: sqlite3.Connection, portfolio_id: int, market: float,
                sector: str | None, sector_fall: float, security: int | None,
                company_fall: float) -> dict:  # fmt: skip
    """Without a choice, the largest sector and the largest company are used."""
    loaded = _load(conn, portfolio_id)
    empty = {"missing": None, "value": None, "scenarios": [], "sectors": [], "holdings": [],
             "sector": None, "security_id": None}  # fmt: skip
    if loaded and (names := loaded[0]["totals"]["missing"]):
        return {**empty, "missing": "Every holding needs a price first. Missing: "
                                    f"{', '.join(names)}."}  # fmt: skip
    if loaded is None or not loaded[3]:
        return {**empty, "missing": "There are no priced holdings to test yet."}
    seen, fund, _, assets, _ = loaded
    value = seen["totals"]["value"]
    if value and value > 0:
        inside = overlap_page.summary(overlap_page.look(conn, seen["holdings"]))["inside"]
        for a in assets:
            a.inside = inside.get(a.ticker)
    known = [s for s in SECTORS if any(a.share_in(s) for a in assets)]
    weights = {s: sum(a.value * a.share_in(s) for a in assets) for s in known}
    if sector not in known:
        sector = max(known, key=weights.get) if known else None
    if security not in {a.security_id for a in assets}:
        single = [a for a in assets if a.sector] or assets  # a fund rarely halves alone
        security = max(single, key=lambda a: a.value).security_id
    return {
        **empty, "value": value, "sectors": known, "sector": sector,
        "security_id": security,
        "holdings": [{"security_id": a.security_id, "ticker": a.ticker} for a in assets],
        "scenarios": scenarios(assets, value, fund, market, sector, sector_fall, security,
                               company_fall),
    }  # fmt: skip


_ratings: OrderedDict[tuple, dict] = OrderedDict()  # working out a rating takes a quarter second


def ratings(conn: sqlite3.Connection, portfolio_id: int) -> dict:
    """Almanac's own rating of each company held. Reused until its data or the day changes."""
    found = []
    held = view(conn, portfolio_id)["holdings"]
    for h in held:
        if (company := h["company_id"]) is None:
            continue
        key = (conn.execute("PRAGMA database_list").fetchone()["file"], company,
               date.today().isoformat(), *conn.execute(
            "SELECT facts_updated_at, (SELECT max(day) || count(*) FROM prices_daily WHERE "
            "security_id = ?), (SELECT count(*) FROM corporate_actions WHERE security_id = ?) "
            "FROM companies WHERE id = ?", (h["security_id"], h["security_id"], company),
        ).fetchone())  # fmt: skip
        if key not in _ratings:
            full = outlook.outlook(conn, company)
            long, short = full["long"], full["short"]
            _ratings[key] = {
                "long": full["labels"][long["rating"]], "lean": long["lean"],
                "short": full["labels"][short["rating"]], "price_on": full["price_on"],
            }  # fmt: skip
            while len(_ratings) > 200:
                _ratings.popitem(last=False)
        found.append({"security_id": h["security_id"], "ticker": h["ticker"],
                      "company_id": company, "weight": h["weight"], **_ratings[key]})  # fmt: skip
    return {"holdings": found, "check": ratings_check(found)}
