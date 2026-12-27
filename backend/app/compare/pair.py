"""Puts the comparison together: links, shared traits, figures, and what may explain the pattern."""

import re
import sqlite3
from datetime import date

from ..companies import overview
from ..connections.store import directory, entities
from ..research import money, percent
from ..valuation.company import TYPES, Books, choose_type
from .links import relations
from .movement import movement

FAR_APART = 100  # days between year ends before we point it out
SAY_GAP = 0.05  # a gap of 5 points or more in a margin or growth rate is worth a sentence
GAPS = {
    "revenue_growth": "sales changed by {}", "gross_margin": "the gross margin was {}",
    "operating_margin": "the operating margin was {}", "net_margin": "the net margin was {}",
    "free_cash_flow_margin": "free cash flow was {} of sales",
    "return_on_equity": "the return on equity was {}",
}  # fmt: skip


def choices(conn: sqlite3.Connection) -> list[dict]:
    """Every company that can be compared: downloaded ones, and the rest of the map.

    `ref` is the company's number here when it is downloaded, otherwise its name on the map.
    """
    on_map = {e["cik"]: e for e in entities(conn).values() if e["cik"]}
    found = []
    for r in conn.execute(
        "SELECT companies.id, companies.cik, companies.name, (SELECT ticker FROM ticker_history "
        "JOIN securities ON securities.id = security_id WHERE company_id = companies.id AND "
        "valid_to IS NULL ORDER BY security_id LIMIT 1) AS ticker FROM companies"
    ):
        entity = on_map.get(r["cik"])
        plain = re.sub(r"\s*/\s*[A-Z ]+/?\s*$", "", r["name"])  # "COSTCO ... /NEW" at the SEC
        found.append({"ref": str(r["id"]), "name": entity["name"] if entity else plain,
                      "ticker": r["ticker"], "company_id": r["id"],
                      "map_key": entity and entity["key"]})  # fmt: skip
    have = {c["map_key"] for c in found}
    found += [
        {"ref": e["key"], "name": e["name"], "ticker": e["ticker"], "company_id": None,
         "map_key": e["key"]}
        for e in directory(conn)["entities"] if e["key"] not in have
    ]  # fmt: skip
    return sorted(found, key=lambda c: (c["company_id"] is None, c["name"].lower()))


def _trait(trait_id: str, title: str, state: str, text: str) -> dict:
    return {"id": trait_id, "title": title, "state": state, "text": text}


def _industry(a: dict, b: dict) -> dict:
    title = "Same industry"
    codes = [x["sic"] for x in (a, b)]
    if all(codes):
        if codes[0] == codes[1]:
            return _trait("industry", title, "found", f"The SEC lists both under {a['industry']}.")
        names = f"{a['name']}: {a['industry']}. {b['name']}: {b['industry']}."
        if codes[0][:2] == codes[1][:2]:
            return _trait("industry", title, "found", f"Closely related industries. {names}")
        return _trait("industry", title, "not_found", names)
    if a["sector"] and b["sector"]:
        same = a["sector"] == b["sector"]
        text = (f"The connections map groups both under {a['sector'].lower()}." if same
                else f"{a['name']}: {a['sector']}. {b['name']}: {b['sector']}.")  # fmt: skip
        return _trait("industry", title, "found" if same else "not_found", text)
    return _trait("industry", title, "unknown", "The industry of at least one is not known here.")


def _shared(links: dict, role: str, title: str) -> dict:
    if links["missing"]:
        return _trait(role, title, "unknown", "At least one is not on the connections map.")
    both = [x["name"] for x in links["shared"][role]]
    if both:
        return _trait(role, title, "found", f"{', '.join(both)}.")
    return _trait(role, title, "not_found", "None on the connections map, which has gaps.")


def _explanations(a: dict, b: dict, links: dict, moved: dict) -> list[dict]:
    """Everything that might explain a shared pattern, including what we cannot check."""
    dealings = [x for x in links["links"] if x["key"] in links["direct"]]
    title = "Direct business between the two"
    if links["missing"]:
        deal = _trait("direct", title, "unknown", "At least one is not on the connections map.")
    elif any(x["direct"] and x["active"] for x in dealings):
        deal = _trait(
            "direct",
            title,
            "found",
            " ".join(x["summary"] for x in dealings if x["direct"] and x["active"]),
        )
    elif dealings:
        what = ("They compete, which is not business with each other. "
                if any(x["active"] for x in dealings) else "It has ended. ")  # fmt: skip
        told = " ".join(x["summary"] for x in dealings)
        deal = _trait("direct", title, "not_found", what + told)
    else:
        deal = _trait("direct", title, "not_found", "None on the connections map, which has gaps.")
    year = next((w for w in moved.get("windows", []) if w["id"] == "1y"), None)
    if moved["missing"] or year is None or year["market"] is None:
        reason = moved["missing"] or (year and (year["missing"] or year["market_missing"])) or ""
        market = _trait("market", "The whole market moving", "unknown", reason)
    else:
        part = abs(year["market"]) < abs(year["value"]) - 0.1
        market = _trait("market", "The whole market moving", "found" if part else "not_found",
                        moved["market_words"])  # fmt: skip
    types = [x["type"] for x in (a, b)]
    if None in types:
        cycle = _trait("type", "Same kind of business", "unknown",
                       "Both companies must be downloaded for this.")  # fmt: skip
    elif types[0] == types[1]:
        cycle = _trait("type", "Same kind of business", "found",
                       f"Almanac values both as: {TYPES[types[0]].lower()}.")  # fmt: skip
    else:
        cycle = _trait("type", "Same kind of business", "not_found",
                       f"{a['name']}: {TYPES[types[0]].lower()}. {b['name']}: "
                       f"{TYPES[types[1]].lower()}.")  # fmt: skip
    later = "Not checked. Almanac has no data for this yet (planned for M7)."
    return [
        deal, _shared(links, "customers", "Customers in common"),
        _shared(links, "suppliers", "Suppliers in common"),
        _shared(links, "competitors", "Competitors in common"), _industry(a, b), cycle, market,
        _trait("rates", "Interest rates", "unknown", later),
        _trait("commodities", "Prices of raw materials", "unknown", later),
        _trait("mood", "Investors' mood and growth hopes", "unknown",
               "Not checked. No free source measures this well for single companies."),
    ]  # fmt: skip


def _figures(a: dict, b: dict) -> dict:
    """The same measures side by side. Nothing is converted between currencies."""
    one, two = a["overview"], b["overview"]
    if not (one and two):
        return {"missing": "Both companies must be downloaded to compare their figures.",
                "rows": [], "differences": [], "notes": []}  # fmt: skip
    if not (a["period"] and b["period"]):
        return {"missing": "The SEC's data has no usable yearly statements for at least one.",
                "rows": [], "differences": [], "notes": []}  # fmt: skip
    notes, rows, said = [], [], []
    apart = abs((date.fromisoformat(a["period"]["end"]) - date.fromisoformat(b["period"]["end"]))
                .days)  # fmt: skip
    if apart > FAR_APART:
        notes.append(f"Their years end {apart} days apart, so they cover different months.")
    if one["currency"] != two["currency"]:
        notes.append(f"They report in {one['currency']} and {two['currency']}. Amounts are not "
                     "converted, so compare only the ratios.")  # fmt: skip

    def side(value, missing, unit, currency, filed_on, url) -> dict:
        return {"value": value, "missing": missing, "unit": unit, "currency": currency,
                "filed_on": filed_on, "url": url}  # fmt: skip

    def cap(o: dict) -> dict:
        c = o["market_cap"]
        return side(c["value"], c["missing"], "money", "USD", c.get("shares_filed_on"),
                    c.get("shares_url"))  # fmt: skip

    def sales(x: dict) -> dict:
        f = x["period"]["figures"].get("revenue")
        gap = None if f else "No usable figure in the SEC's data."
        return side(f and f["value"], gap, "money", x["overview"]["currency"],
                    f and f["filed_on"], f and f["url"])  # fmt: skip

    rows.append({"id": "market_cap", "a": cap(one), "b": cap(two)})
    rows.append({"id": "revenue", "a": sales(a), "b": sales(b)})
    for m, n in zip(one["metrics"], two["metrics"], strict=True):
        pair = [side(x["history"][0]["value"], x["history"][0]["missing"], x["unit"],
                     o["currency"], x["filed_on"], x["url"])
                for x, o in ((m, one), (n, two))]  # fmt: skip
        rows.append({"id": m["id"], "a": pair[0], "b": pair[1]})
        left, right = pair[0]["value"], pair[1]["value"]
        if m["id"] in GAPS and None not in (left, right) and abs(left - right) >= SAY_GAP:
            text = GAPS[m["id"]]
            said.append((abs(left - right),
                         f"At {a['name']}, {text.format(percent(left))}. At {b['name']}: "
                         f"{percent(right)}."))  # fmt: skip
    differences = [t for _, t in sorted(said, reverse=True)[:4]]
    caps = [rows[0][x]["value"] for x in ("a", "b")]
    if all(caps) and max(caps) >= 2 * min(caps):
        big, small = (a, b) if caps[0] > caps[1] else (b, a)
        differences.insert(0, f"{big['name']} is worth about {max(caps) / min(caps):.1f} times as "
                              f"much on the market: {money(max(caps), 'USD')} against "
                              f"{money(min(caps), 'USD')} for {small['name']}.")  # fmt: skip
    return {"missing": None, "rows": rows, "differences": differences, "notes": notes}


def _side(conn: sqlite3.Connection, choice: dict) -> dict:
    company_id, key = choice["company_id"], choice["map_key"]
    entity = next((e for e in entities(conn).values() if e["key"] == key), None) if key else None
    out = {**choice, "sector": entity and entity["sector"], "country": entity and
           entity["country"], "overview": None, "sic": None, "industry": None, "type": None,
           "period": None}  # fmt: skip
    if company_id is not None:
        company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
        books = Books(conn, company)
        out |= {"overview": overview(conn, company_id), "sic": company["sic_code"],
                "industry": company["industry"], "type": choose_type(books)[0],
                "period": books.annual[0] if books.annual else None}  # fmt: skip
    return out


def _takeaway(a: dict, b: dict, links: dict, moved: dict) -> str:
    names = {n["key"]: n["name"] for n in links["nodes"]}
    if links["missing"]:
        text = "Almanac has not looked for a business relationship between these two."
    elif any(x["direct"] and x["active"] for x in links["links"] if x["key"] in links["direct"]):
        text = f"{a['name']} and {b['name']} deal with each other directly."
    elif links["direct"]:
        active = [x for x in links["links"] if x["key"] in links["direct"] and x["active"]]
        text = (f"{a['name']} and {b['name']} compete with each other." if active
                else "Their business with each other has ended.")  # fmt: skip
    elif links["paths"]:
        via = [names[k] for k in links["paths"][0]["stops"][1:-1]]
        text = f"They are linked only through others, such as {' and '.join(via)}."
    else:
        text = "No defensible connection found."
    year = next((w for w in moved.get("windows", []) if w["value"] is not None and
                 w["id"] == "1y"), None)  # fmt: skip
    if year:
        text += f" Over the past year their shares showed {year['words'].split(' means ')[1]}"
    return text


def compare(conn: sqlite3.Connection, a: str, b: str) -> dict | str:
    """The comparison, or in words why there is none."""
    known = {c["ref"]: c for c in choices(conn)}
    # A map name keeps working after the company has been downloaded.
    known |= {c["map_key"]: c for c in known.values() if c["map_key"]}
    if a not in known or b not in known:
        return "At least one of these companies is neither downloaded nor on the map."
    if known[a]["ref"] == known[b]["ref"]:
        return "Choose two different companies."
    one, two = _side(conn, known[a]), _side(conn, known[b])
    links = relations(conn, one["map_key"], two["map_key"])
    moved = movement(conn, one["company_id"], two["company_id"])
    keep = ("ref", "name", "ticker", "company_id", "map_key", "industry", "sector", "country")
    figures = _figures(one, two)
    return {
        "a": {k: one[k] for k in keep} | {"year": one["period"] and one["period"]["label"]},
        "b": {k: two[k] for k in keep} | {"year": two["period"] and two["period"]["label"]},
        "takeaway": _takeaway(one, two, links, moved), "relations": links,
        "explanations": _explanations(one, two, links, moved), "figures": figures,
        "movement": moved,
    }  # fmt: skip
