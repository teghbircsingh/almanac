"""The company note. Every figure comes from the same functions as the app's own pages.

It never reads portfolios, transactions, settings or keys.
"""

import re
import sqlite3
from datetime import date

from .. import companies, outlook, research
from ..connections import surroundings
from ..connections.notes import body as connection_lines
from ..connections.notes import file_name
from ..explain import ENTRIES
from ..fundamentals.statements import statements
from ..metric_warnings import metric_warnings
from ..money_flow import money_flow
from ..research import money, percent
from ..valuation.company import value_company
from .blocks import Note
from .library import learn_link

TITLES = {e.id: e.title for e in ENTRIES}
LINES = ("revenue", "operating_income", "net_income", "free_cash_flow", "cash", "total_debt")
LEANS = {"buy": "leans buy", "hold": "leans hold", "sell": "leans sell"}
ANSWERS = {True: "Yes", False: "No", None: "Unknown"}
ASSUMED = {"growth": "sales growth", "margin": "margin", "roe": "return on equity"}
LEFT_OUT = (
    "Competitive advantage and what the business sells: these need reading, not figures.",
    "Upcoming events: there is no checked source for them yet.",
)
APP = "http://127.0.0.1:8765"


def note_id(company: sqlite3.Row | dict) -> str:
    """The SEC's number, which stays the same when a name, a ticker or the database changes."""
    return f"almanac-company-{company['cik'] or 'local-' + str(company['id'])}"


def display_name(conn: sqlite3.Connection, company: sqlite3.Row) -> str:
    on_map = conn.execute("SELECT name FROM entities WHERE cik = ?", (company["cik"],)).fetchone()
    name = on_map["name"] if on_map else re.sub(r"\s*/\s*[A-Z ]+/?\s*$", "", company["name"])
    return file_name(name).strip(". ")[:100] or f"Company {company['cik']}"


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join(f"| {' | '.join(row)} |" for row in lines)


def _document(label: str, filed_on: str, url: str | None) -> str:
    shown = f"{cell(label)}, {'filed ' if url else ''}{filed_on}"
    return f"[{shown}]({url})" if url else shown


def _sources(items: list[dict]) -> str:
    return "; ".join(_document(s["label"], s["filed_on"], s["url"]) for s in items)


def _callout(kind: str, title: str, text: str) -> str:
    return "\n".join([f"> [!{kind}]- {title}", *(f"> {x}".rstrip() for x in text.splitlines())])


def _value(value: float, unit: str, currency: str | None) -> str:
    if unit == "money":
        return money(value, currency)
    if unit == "percent":
        return percent(value)
    return f"{'−' if value < 0 else ''}{abs(value):,.1f}×"


def ratings(view: dict) -> tuple[str, str]:
    long, labels = view["long"], view["labels"]
    lean = f" ({LEANS[long['lean']]})" if long["lean"] else ""
    return labels[long["rating"]] + lean, labels[view["short"]["rating"]]


def _takeaway(about: dict, told: dict, view: dict) -> str:
    long, short = ratings(view)
    price = about["price"]
    changed = next((s["items"] for s in told["sections"] if s["id"] == "changed"), [])
    points = [
        f"**Kind of business:** {about['industry'] or 'industry unavailable'}. Almanac values it "
        f"as: {told['type_label'].lower()}.",
        f"**Price:** ${price['close']:,.2f} at the close on {price['day']}." if price
        else "**Price:** unavailable.",
        f"**Latest change:** {changed[0]['text']}" if changed
        else "**Latest change:** unavailable.",
        *(f"**Main point for:** {x}" for x in view["long"]["for"][:1]),
        *(f"**Main point against:** {x}" for x in view["long"]["against"][:1]),
    ]  # fmt: skip
    return (
        f"## In 30 Seconds\n\n> [!summary] Long term: {long}. Short term: {short}.\n"
        "> Fixed rules gave these ratings. In our test on past data they were not proven to work.\n"
        "\n" + "\n".join(f"- {p}" for p in points)
    )


def _outlook(view: dict, link) -> str:
    long, short = view["long"], view["short"]
    names = ratings(view)
    out = ["## Current Research Outlook", "",
           f"**{learn_link(link, 'outlook_long', 'Long term')}:** {names[0]}"]  # fmt: skip
    if long["business"]:
        out.append(f"- Business: {long['business']}.")
    if long["price"] and long["price"]["position"]:
        out.append(f"- Price: {long['price']['position']}. {long['price']['found']}")
    if long["missing"]:
        out.append(f"- Why there is no rating: {long['missing']}")
    out += ["", f"**{learn_link(link, 'outlook_short', 'Short term')}:** {names[1]}"]
    out += [f"- {c['title']}: {c['found']}" for c in short["checks"]]
    if short["swing"] is not None:
        out.append(f"- A normal move in a month is about {percent(short['swing'])}, up or down.")
    if long["changes"] or long["wait"]:
        out += ["", "**What would change the long-term rating**",
                *(f"- {x}" for x in long["changes"])]  # fmt: skip
        if long["wait"]:
            out.append(f"- {long['wait']}")
    if view["old_price"]:
        out += ["", "> [!warning] The latest price is more than two weeks old."]
    rows = [[cell(c["title"]), cell(c["rule"]), ANSWERS[c["passed"]], cell(c["found"]),
             _sources(c["sources"]) or "None"]
            for c in [*long["checks"], *short["checks"]]]  # fmt: skip
    if rows:
        checks = table(["Check", "Rule", "Passed", "Found", "Source and date"], rows)
        out += ["", _callout("abstract", "Every check behind the ratings", checks)]
    return "\n".join(out)


def _gap(gap: dict) -> str:
    sign = "+" if gap["ahead"] > 0 else "−" if gap["ahead"] < 0 else ""
    return f"{sign}{abs(gap['ahead']) * 100:.1f} points, ahead {gap['won']} of {gap['of']} times"


def _past(view: dict, record: list[dict]) -> str:
    """The same results the Outlook tab shows, with this company's present rating marked."""
    tested, long, short = outlook.TESTED, view["long"], view["short"]
    now = {"Leans " + long["lean"] if long["lean"] else "Insufficient evidence"}
    now_short = view["labels"][short["rating"]]

    def name(label: str, current: bool) -> str:
        return f"**{label}** (this company now)" if current else label

    longs = table(["Long-term rating", "Times given", "Next year", "Next 3 years"], [
        [name(r["label"], r["label"] in now), f"{r['count']:,}", _gap(r["one_year"]),
         _gap(r["three_years"])] for r in tested["long"]])  # fmt: skip
    shorts = table(["Short-term rating", "Times given", "Next 3 months"], [
        [name(r["label"], r["label"] == now_short), f"{r['count']:,}", _gap(r["three_months"])]
        for r in tested["short"]])  # fmt: skip
    out = [f"## {tested['title']}", "", f"> [!warning] {tested['verdict']}", "",
           "Each figure is the average gap to owning every company equally from the same day.", "",
           longs, "", shorts, "",
           _callout("abstract", "Limits of this test",
                    "\n".join(f"- {x}" for x in tested["limits"])),
           "", "**Ratings given to this company so far**", ""]  # fmt: skip
    if record:
        labels = view["labels"]
        out.append(table(["Price day", "Price", "Long term", "Short term", "Return since"], [
            [r["price_day"], f"${r['price']:,.2f}",
             labels[r["long_term"]] + (f" ({LEANS[r['lean']]})" if r["lean"] else ""),
             labels[r["short_term"]],
             percent(r["since"]) if r["since"] is not None else "Too early"]
            for r in record[:20]]))  # fmt: skip
    else:
        out.append("None saved yet. One is saved after a download that brings a new price.")
    return "\n".join(out)


def _figures(about: dict, years: dict, link) -> str:
    rows, price, cap, currency = [], about["price"], about["market_cap"], about["currency"]
    market = learn_link(link, "market_cap", "Market value", table=True)
    rows.append(["Share price", f"${price['close']:,.2f}", f"Close on {price['day']}",
                 f"{research.PRICE_SOURCE}, {price['day']}"] if price
                else ["Share price", "Unavailable", "", "No prices downloaded."])  # fmt: skip
    rows.append([f"{market}, about", money(cap["value"], "USD"),
                 f"Price on {price['day']}, shares from {cell(cap['shares_period'])}",
                 _document("Share count", cap["shares_filed_on"], cap["shares_url"])]
                if cap["value"] else
                [market, "Unavailable", "", cell(cap["missing"] or "")])  # fmt: skip
    latest = years["periods"][0] if years["periods"] else None
    for line in LINES if latest else ():
        found = latest["figures"].get(line)
        name = learn_link(link, line, TITLES[line], table=True)
        if found is None:
            rows.append([name, "Unavailable", latest["label"], "Not in the SEC's data"])
            continue
        made = " (calculated)" if found["basis"] == "calculated" else ""
        rows.append([name, money(found["value"], currency) + made, latest["label"],
                     _document(found["form"], found["filed_on"], found["url"])])  # fmt: skip
    for metric in about["metrics"]:
        name = learn_link(link, metric["id"], TITLES[metric["id"]], table=True)
        if not metric["history"]:
            continue
        last = metric["history"][0]
        rows.append(
            [name, "Unavailable", last["label"], cell(last["missing"] or "")]
            if last["value"] is None else
            [name, _value(last["value"], metric["unit"], currency) + " (calculated)",
             last["label"], _document("Report", metric["filed_on"], metric["url"])]
        )  # fmt: skip
    text = table(["Figure", "Value", "Period", "Source and date"], rows)
    notes = [*about["warnings"], *cap["notes"]]
    return "## Key Financial Metrics\n\n" + text + "".join(f"\n\n> [!note] {n}" for n in notes)


def _money_flow(flow: dict | None, link) -> str:
    """The two pictures on the Money flow tab, as tables for the latest year."""
    out = ["## Where the Money Goes", ""]
    if not flow or not flow["years"]:
        return "\n".join([*out, "Unavailable. There are no usable yearly statements."])
    year, currency = flow["years"][0], flow["currency"]

    def rows(steps: list[dict], scaled: bool) -> list[list[str]]:
        made = []
        for s in steps:
            name = learn_link(link, s["line"], s["label"], table=True) if s["line"] else s["label"]
            row = [f"**{name}**" if s["kind"] == "total" else name]
            if scaled:
                row.append(f"{'−' if s['per_100'] < 0 else ''}{abs(s['per_100']):.2f}")
            made.append([*row, money(s["amount"], currency)])
        return made

    hundred = learn_link(link, "hundred", "each 100 of sales")
    for key, title, about, head in (
        ("sales", "Sales to profit", f"What happened to {hundred}.",
         ["Step", "Of each 100", "Amount"]),
        ("cash", "Profit to cash", "Why cash differs from profit.", ["Step", "Amount"]),
    ):  # fmt: skip
        part = year[key]
        out += [f"### {title}, {year['label'][0].lower() + year['label'][1:]}", ""]
        if part["steps"]:
            out += [part["takeaway"], "", about, "",
                    table(head, rows(part["steps"], key == "sales")), ""]  # fmt: skip
        else:
            out += [f"Unavailable. {part['problem']}", ""]
    filed = max((s["figure"]["filed_on"] for k in ("sales", "cash") for s in year[k]["steps"]
                 if s["figure"]), default=None)  # fmt: skip
    out.append("A minus takes money away. Bold rows are totals. The rows add up exactly, because "
               "whatever the reports do not explain is shown as a row of its own."
               + (f" Newest filing used: {filed}." if filed else ""))  # fmt: skip
    return "\n".join(out)


def _told(told: dict, title: str, *wanted: str) -> str:
    out = [f"## {title}", ""]
    for section in told["sections"]:
        if section["id"] in wanted:
            if len(wanted) > 1:
                out += [f"### {section['title']}", ""]
            for item in section["items"]:
                seen = _sources(item["sources"])
                out.append(f"- {item['text']} *({item['kind']}{'; ' + seen if seen else ''})*")
            if not section["items"]:
                out.append("Nothing found in the stored figures.")
            out.append("")
    return "\n".join(out).rstrip()


def _valuation(value: dict, told: dict, link) -> str:
    out = ["## Valuation", ""]
    if value["problem"]:
        return "\n".join([*out, f"Unavailable. {value['problem']}"])
    currency, unit = value["currency"], value["unit"]
    what = {"share": "Value per share", "equity": "Value of the owners' part",
            "business": "Value of the whole business, debt included"}[unit]  # fmt: skip

    def show(result: dict | None) -> str:
        worth = result and result[unit]
        if worth is None:
            return "Unavailable"
        if worth < 0:
            return "Below zero"
        return f"${worth:,.2f}" if unit == "share" else money(worth, currency)

    def assumed(name: str) -> str:
        return ", ".join(f"{ASSUMED[k]} {percent(v)}" for k, v in value["scenarios"][name].items()
                         if k in ASSUMED)  # fmt: skip

    out += [f"{what}, in three {learn_link(link, 'scenarios', 'stories')} and at three "
            f"{learn_link(link, 'discount_rate', 'discount rates')}. These are estimates that "
            "start from the company's past, not forecasts.", "",
            table(["Case", "Assumes", *(f"At {percent(r)}" for r in value["rates"])],
                  [[name.capitalize(), assumed(name), *map(show, value["results"][name])]
                   for name in ("bear", "base", "bull")])]  # fmt: skip
    if value["price"]:
        out += ["", f"The share price was ${value['price']['close']:,.2f} on "
                    f"{value['price']['day']}."]  # fmt: skip
    basis = [_document(TITLES.get(b["id"], b["id"]), b["filed_on"], b["url"])
             for b in value["basis"] if b["filed_on"]]  # fmt: skip
    if basis:
        out += ["", f"**Starts from:** {'; '.join(basis)}."]
    if value["warnings"]:
        out += ["", _callout("warning", "Weak spots in this estimate",
                             "\n".join(f"- {w}" for w in value["warnings"]))]  # fmt: skip
    return "\n".join(out) + "\n\n" + _told(told, "What the Market Expects", "price")


def _warnings(found: list[dict]) -> str:
    out = ["## Figures That May Mislead", ""]
    if not found:
        return "\n".join([*out, "None of Almanac's ten warning rules apply. That is not proof that "
                                "nothing is wrong."])  # fmt: skip
    for w in found:
        out += [f"> [!warning] {w['title']}", f"> {w['because']}", f"> **Check:** {w['check']}",
                f"> Source: {_sources(w['sources'])}", ""]  # fmt: skip
    return "\n".join(out).rstrip()


def _connections(conn: sqlite3.Connection, key: str | None, link) -> tuple[str, list[str]]:
    head = "## Key Relationships\n\n"
    found = surroundings(conn, key, most=1000) if key else None
    if found is None:
        return head + ("This company is not on Almanac's connections map. That does not mean it "
                       "has no important relationships."), []  # fmt: skip
    ciks = {r["key"]: r["cik"] for r in conn.execute("SELECT key, cik FROM entities")}

    def to(entity: dict) -> str:
        cik = ciks.get(entity["key"])
        return link(f"almanac-company-{cik}", entity["name"]) if cik else entity["name"]

    text = "\n".join(connection_lines(found, key, to)).replace("\n## ", "\n### ")
    text = "### " + text.removeprefix("## ") if text.startswith("## ") else text
    checked = max((x["last_checked"] for x in found["links"]), default=None)
    seen = f"Checked in filings on {checked}. The map has gaps.\n\n" if checked else ""
    related = [to(n) for n in found["nodes"] if n["key"] != key]
    return head + seen + text.strip(), sorted({r for r in related if r.startswith("[[")})


def build(conn: sqlite3.Connection, company_id: int, link, seen: dict | None = None,
          theses: list[dict] | tuple = ()) -> Note:  # fmt: skip
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    name = display_name(conn, company)
    from .reasoning import thesis_lines

    about, told = companies.overview(conn, company_id), research.summary(conn, company_id)
    view = outlook.outlook(conn, company_id)
    if seen is not None:
        seen[company_id] = view
    days = companies.price_history(conn, company_id)["days"]
    relations, related = _connections(conn, about["map_key"], link)
    today = date.today().isoformat()
    gaps = [*told["gaps"], *LEFT_OUT, *told["not_covered"]]
    blocks = {
        "takeaway": _takeaway(about, told, view),
        "outlook": _outlook(view, link),
        "past-results": _past(view, outlook.past_ratings(conn, company_id, days)),
        "figures": _figures(about, statements(conn, company_id), link),
        "money-flow": _money_flow(money_flow(conn, company_id), link),
        "health": _told(told, "Financial Health", "changed", "quality", "strength"),
        "bull": _told(told, "Bull Case", "for"),
        "bear": _told(told, "Bear Case", "against"),
        "valuation": _valuation(value_company(conn, company_id), told, link),
        "warnings": _warnings(metric_warnings(conn, company_id) or []),
        "connections": relations,
        "theses": "## Your Theses\n\n" + thesis_lines(theses, link) if theses else "",
        "gaps": "## What This Note Leaves Out\n\n" + "\n".join(f"- {g}" for g in gaps)
                + "\n\n**Questions to ask yourself**\n"
                + "\n".join(f"- {q}" for q in told["questions"]),
        "sources": "## Sources\n\n"
                   f"- [All filings by this company, sec.gov](https://www.sec.gov/cgi-bin/"
                   f"browse-edgar?action=getcompany&CIK={company['cik']})\n"
                   f"- [This company in Almanac]({APP}/companies/{company_id}), while it is "
                   "running\n- Prices: Alpaca. Each figure above names its own filing and date.",
    }  # fmt: skip
    blocks = {k: v for k, v in blocks.items() if v}
    properties = {
        "id": note_id(company), "title": name, "note_type": "company",
        "ticker": about["ticker"] or "", "sector": about["industry"] or "",
        "created": today, "updated": today, "source_timestamp": view["figures_to"] or "",
        "data_freshness": view["price_on"] or "", "related": related,
        "generated_by": "template", "tags": ["company"],
    }  # fmt: skip
    heading = f"{name} — {about['ticker']}" if about["ticker"] else name
    # A dollar sign can start a formula in Obsidian.
    return Note(heading, properties, {k: v.replace("$", "\\$") for k, v in blocks.items()}, True)
