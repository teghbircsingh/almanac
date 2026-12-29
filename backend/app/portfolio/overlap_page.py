"""The same-bet page: joins the overlap math with fund reports, industries and the map."""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date

from .. import prices
from ..compare.statistics import aligned_returns, correlation
from ..connections.guide import KINDS
from ..connections.store import connections, entities
from . import overlap
from .names import keys, known_names
from .overlap import Holding
from .sectors import sector as sector_of
from .view import view

OLD_REPORT_DAYS = 200  # a report covers a quarter and arrives 60 days after its end
MOST_COMPANIES, MOST_PAIRS, MOST_SHARED = 30, 8, 12
YEAR, FEWEST_DAYS = 252, 60
TRADE = ("supplies", "manufactures", "licenses")
THEME = "AI chips and data centers"
LIMITS = (
    "Funds publish what they hold about 60 days after the end of each quarter. They may have "
    "changed since.",
    "Fund reports give names, not tickers. A company that cannot be matched with certainty is "
    "counted apart, so an overlap can be missed.",
    "Funds that use swaps or futures, such as leveraged ones, move more than their shares suggest. "
    "Funds held by your funds are not opened.",
    "The map covers a small group of chip and AI companies. For all others, shared customers and "
    "suppliers are not known.",
    "Not checked: sensitivity to interest rates, oil or other raw materials, and factors such as "
    "company size. Where companies earn their sales is not known either.",
    "Different names are no proof of safety. In a crisis most shares fall together.",
)


@dataclass
class Look:
    """What the portfolio holds once opened up. Kept so that several pages can use it."""

    holdings: list[Holding]
    about: list[dict]  # one per holding: what it is, and its report
    names: dict[str, str]
    countries: dict[str, str]
    sectors: dict[str, tuple[str | None, str | None]]  # company: sector, industry

    @property
    def opened(self) -> bool:
        return any(h.is_fund for h in self.holdings)

    @property
    def closed(self) -> list[str]:
        return [h.ticker for h in self.holdings if overlap.CLOSED in h.parts]


def _ciks(company_keys) -> dict[str, int]:
    return {k: int(k[4:]) for k in company_keys if k.startswith("cik:")}


def _report(conn: sqlite3.Connection, fund_key: str) -> sqlite3.Row:
    return conn.execute(
        "SELECT * FROM fund_reports WHERE fund_key = ? ORDER BY period_end DESC, filed_on DESC, "
        "id DESC LIMIT 1", (fund_key,),
    ).fetchone()  # fmt: skip


class _Reader:
    """Turns tickers into holdings, and remembers what each company is called."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn, self.match = conn, known_names(conn)
        self.names: dict[str, str] = {}
        self.countries: dict[str, str] = {}

    def read(self, ticker: str, weight: float, company_id: int | None) -> tuple[Holding, dict]:
        conn = self.conn
        about = {"ticker": ticker, "weight": weight, "state": "company", "problem": None,
                 "report": None}  # fmt: skip
        if company_id is not None:
            row = conn.execute("SELECT cik, name FROM companies WHERE id = ?",
                               (company_id,)).fetchone()  # fmt: skip
            key = f"cik:{row['cik']}" if row["cik"] else f"name:{keys(row['name'])[0]}"
            self.names[key] = row["name"]
            return overlap.direct(ticker, weight, key), about
        check = conn.execute("SELECT * FROM fund_checks WHERE ticker = ?", (ticker,)).fetchone()
        if check and check["fund_key"] and (report := _report(conn, check["fund_key"])):
            return self._fund(ticker, weight, report), {**about, "state": "fund",
                                                        "report": self._about(report)}  # fmt: skip
        listed = conn.execute("SELECT cik, name FROM sec_listings WHERE ticker = ?",
                              (ticker,)).fetchone()  # fmt: skip
        if check and not check["is_fund"] and listed:
            self.names[key := f"cik:{listed['cik']}"] = listed["name"]
            return overlap.direct(ticker, weight, key), about
        return overlap.closed(ticker, weight), {
            **about, "state": "closed", "problem": check["problem"] if check else None}  # fmt: skip

    def _fund(self, ticker: str, weight: float, report: sqlite3.Row) -> Holding:
        rows = []
        for r in self.conn.execute(
            "SELECT name, kind, country, percent FROM fund_holdings WHERE report_id = ? "
            "ORDER BY position", (report["id"],),
        ):  # fmt: skip
            cik = self.match.cik(r["name"])
            key = f"cik:{cik}" if cik else f"name:{keys(r['name'])[0]}"
            rows.append((key, r["kind"], r["percent"]))
            if r["kind"] == "share":
                self.names.setdefault(key, r["name"])
                if r["country"]:
                    self.countries.setdefault(key, r["country"])
        return overlap.fund(ticker, weight, rows, json.loads(report["other_json"]))

    def _about(self, r: sqlite3.Row) -> dict:
        count = self.conn.execute(
            "SELECT count(*) FROM fund_holdings WHERE report_id = ? AND kind = 'share'",
            (r["id"],)).fetchone()[0]  # fmt: skip
        age = (date.today() - date.fromisoformat(r["period_end"])).days
        return {"name": r["name"], "period_end": r["period_end"], "filed_on": r["filed_on"],
                "url": r["url"], "shares": count, "old": age > OLD_REPORT_DAYS}  # fmt: skip

    def look(self, found: list[tuple[Holding, dict]]) -> Look:
        holdings = [h for h, _ in found]
        ciks = _ciks({k for h in holdings for k in h.inside})
        codes = {r[0]: (sector_of(r[1]), r[2]) for r in self.conn.execute(
            "SELECT cik, sic_code, industry FROM company_industries UNION ALL "
            "SELECT cik, sic_code, industry FROM companies WHERE cik IS NOT NULL")}  # fmt: skip
        return Look(holdings, [a for _, a in found], self.names, self.countries,
                    {k: codes[c] for k, c in ciks.items() if c in codes})  # fmt: skip


def look(conn: sqlite3.Connection, held: list[dict]) -> Look:
    """`held` are the page's holdings, each with a weight."""
    reader = _Reader(conn)
    return reader.look([reader.read(h["ticker"], h["weight"], h["company_id"]) for h in held])


def summary(seen: Look) -> dict:
    """What the health section and the stress tests need."""
    rows = overlap.companies(seen.holdings)
    twice = [r for r in rows if len(r["routes"]) > 1 and r["weight"] > 0]
    known = [g for g in _sectors(seen, rows) if g["known"]]
    name = lambda r: r["routes"][0]["ticker"] if r["direct"] else seen.names[r["key"]]  # noqa: E731
    return {
        "opened": seen.opened, "closed": seen.closed,
        "top": {"name": name(rows[0]), "weight": rows[0]["weight"]} if rows else None,
        "twice": [{"name": name(r), "weight": r["weight"],
                   "tickers": [x["ticker"] for x in r["routes"]]} for r in twice],
        "sector": known[0] if known else None,
        "equal": overlap.equal_companies(seen.holdings),
        "inside": {h.ticker: _fund_sectors(seen, h) for h in seen.holdings if h.is_fund},
    }  # fmt: skip


def _fund_sectors(seen: Look, h: Holding) -> dict[str, float]:
    out: dict[str, float] = {}
    for key, share in h.inside.items():
        if name := seen.sectors.get(key, (None, None))[0]:
            out[name] = out.get(name, 0.0) + share
    return out


def _grouped(rows: list[dict], name_of, seen: Look, unknown: str) -> list[dict]:
    """Largest first, with what is unknown last."""
    found: dict[str | None, dict] = {}
    for r in rows:
        name = name_of(r["key"])
        group = found.setdefault(name, {"name": name or unknown, "known": name is not None,
                                        "weight": 0.0, "companies": []})  # fmt: skip
        group["weight"] += r["weight"]
        if len(group["companies"]) < 5:
            group["companies"].append({"name": seen.names[r["key"]], "weight": r["weight"]})
    return sorted(found.values(), key=lambda g: (not g["known"], -g["weight"]))


def _sectors(seen: Look, rows: list[dict]) -> list[dict]:
    return _grouped(rows, lambda k: seen.sectors.get(k, (None, None))[0], seen, "Not known")


def _on_map(conn: sqlite3.Connection, seen: Look, rows: list[dict]) -> dict:
    """Held companies that are on the connections map, and the partners that several share."""
    people, links = entities(conn), [x for x in connections(conn) if x["active"]]
    by_key = {f"cik:{e['cik']}": i for i, e in people.items() if e["cik"]}
    by_key |= {f"name:{keys(e['name'])[0]}": i for i, e in people.items()
               if not e["cik"] and e["kind"] != "undisclosed"}  # fmt: skip
    held = {by_key[r["key"]]: r for r in rows if r["key"] in by_key and r["weight"] > 0}
    groups: dict[tuple[str, int], list[tuple[int, dict]]] = {}
    for x in links:
        if x["type"] not in TRADE:
            continue
        for me, other, role in ((x["from_id"], x["to_id"], "customer"),
                                (x["to_id"], x["from_id"], "supplier")):  # fmt: skip
            if me in held and people[other]["kind"] != "undisclosed":
                groups.setdefault((role, other), []).append((me, x))
    shared = []
    for (role, other), found in groups.items():
        mine = {me: x for me, x in found}
        if len(mine) < 2:
            continue
        shared.append({
            "role": role, "key": people[other]["key"], "name": people[other]["name"],
            "held": held[other]["weight"] if other in held else None,
            "weight": sum(held[me]["weight"] for me in mine),
            "companies": sorted(({"key": people[me]["key"], "name": people[me]["name"],
                                  "weight": held[me]["weight"], "link": x["key"]}
                                 for me, x in mine.items()), key=lambda c: -c["weight"]),
        })  # fmt: skip
    shared.sort(key=lambda s: (-s["weight"], s["role"], s["name"]))
    shown = set(held) | {next(i for i, e in people.items() if e["key"] == s["key"])
                         for s in shared}  # fmt: skip
    used = [x for x in links if x["from_id"] in shown and x["to_id"] in shown]
    order = sorted(shown, key=lambda i: (-held[i]["weight"] if i in held else 0, people[i]["name"]))
    nodes = [
        people[i] | {"distance": 0 if i in held else 1, "parent": None, "open": False, "hidden": 0}
        for i in order
    ]
    return {
        "shared": shared,
        "held": [{"key": people[i]["key"], "name": people[i]["name"], "weight": r["weight"],
                  "routes": [x["ticker"] for x in r["routes"]]} for i, r in held.items()],
        "weight": sum(r["weight"] for r in held.values()),
        "map": {
            "center": "", "nodes": nodes, "left_out": 0, "most": len(people),
            "links": [{k: v for k, v in x.items() if k not in ("id", "from_id", "to_id")}
                      | {"from": people[x["from_id"]]["key"], "to": people[x["to_id"]]["key"]}
                      for x in used],
            "kinds": [asdict(k) for k in KINDS.values()],
        },
    }  # fmt: skip


def _load(conn: sqlite3.Connection, portfolio_id: int) -> dict | str:
    """The page's holdings, or the reason there is nothing to look at."""
    seen = view(conn, portfolio_id)
    if seen["problem"]:
        return seen["problem"]
    if not seen["holdings"]:
        return "You hold no shares in this portfolio."
    if missing := seen["totals"]["missing"]:
        return f"Every holding needs a price first. Missing: {', '.join(missing)}."
    if seen["totals"]["value"] <= 0:
        return "The portfolio is worth nothing, so shares of it cannot be worked out."
    return seen


def _tickers(conn: sqlite3.Connection, ciks: list[int]) -> dict[int, str]:
    marks = ",".join("?" * len(ciks))
    found: dict[int, str] = {}
    for cik, ticker in conn.execute(
        f"SELECT cik, ticker FROM sec_listings WHERE cik IN ({marks}) "
        "ORDER BY length(ticker), ticker", ciks,
    ):  # fmt: skip
        found.setdefault(cik, ticker)
    return found


def _unknown(seen: Look, rows: list[dict]) -> list[int]:
    """Companies without an industry that could be looked up, largest first."""
    ciks = _ciks(r["key"] for r in rows)
    return [ciks[r["key"]] for r in rows if r["key"] in ciks and r["key"] not in seen.sectors
            and r["weight"] > 0]  # fmt: skip


def overlap_view(conn: sqlite3.Connection, portfolio_id: int) -> dict:
    loaded = _load(conn, portfolio_id)
    if isinstance(loaded, str):
        return {"ready": False, "missing": loaded}
    seen = look(conn, loaded["holdings"])
    rows = overlap.companies(seen.holdings)
    cash = loaded["totals"]["cash"]
    split = overlap.parts(seen.holdings)
    shown = rows[:MOST_COMPANIES] + [r for r in rows[MOST_COMPANIES:] if r["direct"]]
    ciks = _ciks(r["key"] for r in shown)
    tickers = _tickers(conn, list(ciks.values()))
    pages = {r["cik"]: r["id"] for r in conn.execute("SELECT id, cik FROM companies")}
    twice = [r for r in rows if len(r["routes"]) > 1 and r["weight"] > 0]
    compared = [h for h in seen.holdings if h.inside][:MOST_PAIRS] if seen.opened else []
    unknown = _unknown(seen, rows)
    on_map = _on_map(conn, seen, rows)
    return {
        "ready": True, "missing": None, "opened": seen.opened, "closed": seen.closed,
        "holdings": seen.about,
        "companies": [{**r, "name": seen.names[r["key"]], "ticker": tickers.get(ciks.get(r["key"])),
                       "company_id": pages.get(ciks.get(r["key"])),
                       "matched": r["key"] in ciks} for r in shown],
        "company_count": len(rows), "in_companies": sum(r["weight"] for r in rows),
        "parts": [{"id": k, "name": overlap.PART_NAMES[k], "weight": v}
                  for k, v in split.items() if abs(v) >= 0.0005],
        "cash": None if cash is None else cash / loaded["totals"]["value"],
        "top_ten": sum(r["weight"] for r in rows[:10]),
        "equal": overlap.equal_companies(seen.holdings),
        "twice": {"count": len(twice), "weight": sum(r["weight"] for r in twice)},
        "pairs": None if len(compared) < 2 else {
            "tickers": [h.ticker for h in compared],
            "cells": [[overlap.shared(a, b) for b in compared] for a in compared],
            "left_out": sum(bool(h.inside) for h in seen.holdings) - len(compared),
        },
        "sectors": _sectors(seen, rows),
        "industries": [g for g in _grouped(rows, lambda k: seen.sectors.get(k, (0, None))[1],
                                           seen, "Not known") if g["known"]][:8],
        "countries": _grouped(rows, seen.countries.get, seen, "Not known") if seen.opened else [],
        "to_look_up": {"count": len(unknown),
                       "weight": sum(r["weight"] for r in rows
                                     if r["key"] in {f"cik:{c}" for c in unknown})},
        "theme": {"name": THEME, "weight": on_map["weight"], "companies": on_map["held"]},
        "shared": on_map["shared"][:MOST_SHARED], "map": on_map["map"],
        "limits": LIMITS,
    }  # fmt: skip


def to_open(conn: sqlite3.Connection, portfolio_id: int) -> list[str]:
    """Holdings that may be funds. Companies you downloaded need no question."""
    return [h["ticker"] for h in view(conn, portfolio_id)["holdings"] if h["company_id"] is None]


def to_look_up(conn: sqlite3.Connection, portfolio_id: int) -> list[int]:
    loaded = _load(conn, portfolio_id)
    if isinstance(loaded, str):
        return []
    seen = look(conn, loaded["holdings"])
    return _unknown(seen, overlap.companies(seen.holdings))


# --- try adding one ---


def _moves(conn: sqlite3.Connection, security_id: int | None, held: list[dict]) -> list[dict]:
    """Correlation of the new one with your largest holdings, where both have prices."""
    if security_id is None:
        return []

    def days(s: int) -> list[tuple[str, float]]:
        return [(d.day, d.total_return) for d in prices.history(conn, s)]

    def spin_offs(s: int) -> frozenset[str]:
        return frozenset(r[0] for r in conn.execute(
            "SELECT effective_on FROM corporate_actions WHERE kind = 'spin_off' AND "
            "security_id = ?", (s,)))  # fmt: skip

    mine, out = days(security_id), []
    for h in [h for h in held if h["security_id"] != security_id][:5]:
        skip = spin_offs(security_id) | spin_offs(h["security_id"])
        rows = aligned_returns(mine, days(h["security_id"]), skip=skip)[-YEAR:]
        r = correlation([x[1] for x in rows], [x[2] for x in rows]) if (
            len(rows) >= FEWEST_DAYS) else None  # fmt: skip
        if r is not None:
            out.append({"ticker": h["ticker"], "value": r, "days": len(rows), "to": rows[-1][0]})
    return out


def _measures(conn: sqlite3.Connection, seen: Look) -> tuple[dict, list[dict], dict]:
    rows = overlap.companies(seen.holdings)
    on_map = _on_map(conn, seen, rows)
    known = [g for g in _sectors(seen, rows) if g["known"]]
    return {
        "largest": {"name": seen.names[rows[0]["key"]], "weight": rows[0]["weight"]}
        if rows else None,
        "top_ten": sum(r["weight"] for r in rows[:10]),
        "sector": {"name": known[0]["name"], "weight": known[0]["weight"]} if known else None,
        "sector_unknown": sum(r["weight"] for r in rows if not seen.sectors.get(r["key"], (0,))[0]),
        "theme": on_map["weight"], "equal": overlap.equal_companies(seen.holdings),
    }, rows, on_map  # fmt: skip


def try_adding(conn: sqlite3.Connection, portfolio_id: int, ticker: str, amount: float,
               new_money: bool) -> dict:  # fmt: skip
    """The portfolio before and after a purchase that is never made or saved."""
    loaded = _load(conn, portfolio_id)
    if isinstance(loaded, str):
        return {"ready": False, "missing": loaded, "can_open": False}
    value, cash = loaded["totals"]["value"], loaded["totals"]["cash"]
    if not new_money and (cash is None or cash < amount):
        return {"ready": False, "can_open": False, "missing":
                "This portfolio does not follow cash, so choose new money." if cash is None else
                f"There is only ${max(cash, 0):,.2f} of cash in this portfolio."}  # fmt: skip
    known = conn.execute(
        "SELECT security_id, company_id FROM ticker_history JOIN securities ON id = security_id "
        "WHERE ticker = ? AND valid_to IS NULL", (ticker,)).fetchone()  # fmt: skip
    reader = _Reader(conn)
    found = [reader.read(h["ticker"], h["weight"], h["company_id"]) for h in loaded["holdings"]]
    extra, about = reader.read(ticker, 1.0, known["company_id"] if known else None)
    if about["state"] == "closed":
        return {"ready": False, "can_open": about["problem"] is None, "missing":
                about["problem"] or f"Almanac does not know what {ticker} is yet. The SEC's lists "
                "and fund reports can tell."}  # fmt: skip
    after_all = overlap.add([h for h, _ in found], extra, value, amount, new_money)
    everything = reader.look([(h, {}) for h in after_all])  # includes the new one's sectors
    before = Look([h for h, _ in found], [], reader.names, reader.countries, everything.sectors)
    first, had, _ = _measures(conn, before)
    then, _, on_map = _measures(conn, everything)
    owned = {r["key"] for r in had if r["weight"] > 0}
    in_companies = {k: s for k, s in extra.inside.items() if s > 0}
    size = sum(in_companies.values())
    new = {k: s for k, s in in_companies.items() if k not in owned}
    their = {f"cik:{e['cik']}" if e["cik"] else "": e["key"] for e in entities(conn).values()}
    mine = {their[k] for k in in_companies if k in their}
    had_sectors = {before.sectors.get(k, (None,))[0] for k in owned}
    new_sectors = _fund_sectors(everything, extra)
    fresh = sorted(n for n, s in new_sectors.items() if n not in had_sectors and s >= 0.05)
    outcome = overlap.verdict(first["equal"], then["equal"],
                              first["sector"]["weight"] if first["sector"] else 0.0,
                              then["sector"]["weight"] if then["sector"] else 0.0)  # fmt: skip
    report = about["report"]
    return {
        "ready": True, "missing": None, "ticker": ticker, "amount": amount, "new_money": new_money,
        "report": report, "is_fund": extra.is_fund,
        "name": report["name"] if report else reader.names[next(iter(extra.inside))],
        "weight": amount / (value + amount if new_money else value),
        "before": first, "after": then, "verdict": outcome,
        "already": {"share": size - sum(new.values()), "new": sum(new.values()),
                    "new_count": len(new), "rest": 1 - size},
        "new_sectors": fresh,
        "shared": [s for s in on_map["shared"]
                   if any(c["key"] in mine for c in s["companies"])][:5],
        "map": on_map["map"],
        "moves": _moves(conn, known["security_id"] if known else None, loaded["holdings"]),
    }  # fmt: skip
