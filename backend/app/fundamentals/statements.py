"""Turns stored facts into standard statements, keeping the source of every figure.

Rules:
- Periods come from the dates on the facts. The SEC's fiscal-year field describes the
  filing, not the number, so it is not used.
- The latest filing wins, and earlier versions are listed when they differ.
- Letters to shareholders about votes (14A, 14C) are skipped. Their pay tables repeat net income,
  sometimes in millions without saying so: Arista's 3,511 million became 3,511 dollars.
- A worked-out figure says how it was worked out. A missing one says so.
- `as_of` hides everything filed later, which answers "what was known on that day?".
"""

import math
import sqlite3
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta

from ..prices import split_ratio
from .lines import HELPERS, LINES, SUMS, Line

YEAR_DAYS = range(350, 381)  # 52 and 53-week years included
ANNUAL_FORMS = ("10-K", "20-F", "40-F")
SPLITS = (1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50)
ANCHORS = ("net_income", "net_income_all", "pretax_income", "operating_cash_flow")


@dataclass(frozen=True)
class Version:
    value: float
    filed_on: str
    form: str
    url: str


@dataclass(frozen=True)
class Figure:
    value: float
    filed_on: str
    form: str
    url: str
    tag: str
    basis: str = "reported"  # or "calculated"
    method: str | None = None
    original_value: float | None = None  # what was filed, when we corrected its scale
    earlier: tuple[Version, ...] = ()  # different values filed before, oldest first
    notes: tuple[str, ...] = ()


@dataclass
class Period:
    start: str
    end: str
    label: str
    figures: dict[str, Figure] = field(default_factory=dict)


Key = tuple[str, str]  # (start, end); start is "" for a balance on one day


class Facts:
    """One company's facts, grouped by tag and period, oldest filing first."""

    def __init__(self, conn: sqlite3.Connection, company_id: int, as_of: str | None):
        wanted = {tag for line in (*LINES, *HELPERS.values()) for tag in line.tags}
        marks = ",".join("?" * len(wanted))
        rows = conn.execute(
            f"SELECT tag, unit, period_start, facts.period_end, value, form, filed_on, url "
            f"FROM facts JOIN concepts ON concepts.id = concept_id "
            f"JOIN filings ON filings.id = filing_id "
            f"WHERE facts.company_id = ? AND taxonomy IN ('us-gaap', 'ifrs-full') "
            f"AND tag IN ({marks}) AND filed_on <= ? AND form NOT LIKE '%14A' "
            f"AND form NOT LIKE '%14C' ORDER BY filed_on, accession",
            (company_id, *wanted, as_of or "9999-12-31"),
        ).fetchall()
        # Some foreign companies add a US dollar translation of the latest year.
        # The currency with the most figures is the one they actually report in.
        money = Counter(r["unit"] for r in rows if len(r["unit"]) == 3)
        self.currency = money.most_common(1)[0][0] if money else None
        units = {
            "money": self.currency,
            "per_share": f"{self.currency}/shares",
            "shares": "shares",
        }
        self._unit = units
        self.splits = _known_splits(conn, company_id, as_of)
        self._by_tag: dict[tuple[str, str], dict[Key, list[Version]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for r in rows:
            version = Version(r["value"], r["filed_on"], r["form"], r["url"])
            self._by_tag[r["tag"], r["unit"]][r["period_start"], r["period_end"]].append(version)
        self._drop_partial_revenue()

    def _drop_partial_revenue(self) -> None:
        """Some companies put one part of their sales under the plain "Revenues" label.

        General Mills, BlackRock and Hershey each did in some years. A lower figure alone proves
        nothing: rebates (Mastercard) and hedging losses (EQT) truly push revenue below sales to
        customers. So it is dropped only if it is under a quarter of those sales, or cannot be
        the total: below the same year's first months, below the cost of goods in a profitable
        year, or when all costs plus operating income add up to sales to customers instead.
        """

        def latest(tag: str) -> dict[Key, float]:
            found = self._by_tag.get((tag, self.currency), {})
            return {key: versions[-1].value for key, versions in found.items()}

        def is_partial(key: Key, total: float, sales: float) -> bool:
            if total < 0.25 * sales:
                return True
            if any(end < key[1] and value > total for end, value in so_far[key[0]]):
                return True
            if key not in profit:
                return False
            if profit[key] > 0 and any(cost.get(key, 0) > total for cost in goods):
                return True
            sums = [cost[key] + profit[key] for cost in costs if key in cost]
            return any(abs(s - sales) < 0.005 * sales for s in sums)

        plain, profit = latest("Revenues"), latest("OperatingIncomeLoss")
        costs = [latest(tag) for tag in HELPERS["all_costs"].tags]
        goods = [latest(tag) for tag in HELPERS["goods_costs"].tags]
        so_far: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for (start, end), value in plain.items():
            so_far[start].append((end, value))
        for tag in ("RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"):
            for key, sales in latest(tag).items():
                total = plain.get(key)
                if total is not None and 0 <= total < 0.9 * sales and is_partial(key, total, sales):
                    self._by_tag["Revenues", self.currency].pop(key, None)

    def series(self, line: Line, tag: str) -> dict[Key, list[Version]]:
        return self._by_tag.get((tag, self._unit[line.unit]), {})


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def _near(a: str, b: str, days: int = 4) -> bool:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= days


def _next_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def _pretty(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d:%b} {d.day}, {d.year}"


def _anchor_periods(facts: Facts) -> Counter[Key]:
    found: Counter[Key] = Counter()
    for name in ANCHORS:
        line = HELPERS.get(name) or next(x for x in LINES if x.id == name)
        for tag in line.tags:
            for key, versions in facts.series(line, tag).items():
                found[key] += len(versions)
    return found


def _annual_periods(facts: Facts) -> list[Key]:
    """Twelve-month periods from annual reports, oldest first, one per fiscal year end."""
    votes: Counter[Key] = Counter()
    for name in ANCHORS:
        line = HELPERS.get(name) or next(x for x in LINES if x.id == name)
        for tag in line.tags:
            for (start, end), versions in facts.series(line, tag).items():
                if start and _days(start, end) in YEAR_DAYS:
                    votes[start, end] += sum(v.form.startswith(ANNUAL_FORMS) for v in versions)
    chosen: list[Key] = []
    for key, count in votes.most_common():
        if count and all(
            abs((date.fromisoformat(key[1]) - date.fromisoformat(k[1])).days) > 300 for k in chosen
        ):
            chosen.append(key)
    return sorted(chosen, key=lambda k: k[1])


def _is_rounding(rough: float, exact: float) -> bool:
    """True when `rough` is `exact` with fewer digits, such as 57.0 billion for 57,048 million."""
    if abs(rough) < 1000 or rough == exact or rough % 1:
        return False
    step = 10 ** (len(text := str(abs(int(rough)))) - len(text.rstrip("0")))
    return exact % step != 0 and abs(rough - exact) <= step / 2


def _figure(tag: str, versions: list[Version]) -> Figure:
    # Reports often repeat an old figure in rounded form. That is not a restatement.
    kept: list[Version] = []
    for v in versions:
        if kept and _is_rounding(v.value, kept[-1].value):
            continue
        kept.append(v)
    versions, last = kept, kept[-1]
    earlier: list[Version] = []
    for v in versions[:-1]:
        if v.value != last.value and (not earlier or earlier[-1].value != v.value):
            earlier.append(v)
    return Figure(last.value, last.filed_on, last.form, last.url, tag, earlier=tuple(earlier))


def _find(facts: Facts, line: Line, start: str, end: str) -> Figure | None:
    """The figure a company reported for exactly this period (allowing a few days' slack)."""
    for tag in line.tags:
        series = facts.series(line, tag)
        if line.is_balance:
            if versions := series.get(("", end)):
                return _figure(tag, versions)
        elif versions := series.get((start, end)):
            return _figure(tag, versions)
        else:
            for (s, e), versions in series.items():
                if s and e == end and _near(s, start):
                    return _figure(tag, versions)
    return None


def _calculated(value: float, method: str, *parts: Figure) -> Figure:
    newest = max(parts, key=lambda p: p.filed_on)
    notes = tuple(dict.fromkeys(n for p in parts for n in p.notes))
    if any(p.earlier for p in parts) and len({p.filed_on for p in parts}) > 1:
        notes += ("Combines figures from reports filed on different dates, one since restated",)
    return Figure(
        value, newest.filed_on, newest.form, newest.url,
        " and ".join(dict.fromkeys(p.tag for p in parts)), "calculated", method, notes=notes,
    )  # fmt: skip


def _fill_gaps(period: Period, helpers: dict[str, Figure | None]) -> None:
    """Work out lines a company left out, from lines it did report."""
    f = period.figures
    whole, minority = helpers.get("net_income_all"), helpers.get("net_income_minority")
    if "net_income" not in f and whole and minority:
        f["net_income"] = _calculated(
            whole.value - minority.value,
            "Total net income minus the share belonging to minority owners", whole, minority,
        )  # fmt: skip
    income, tax = whole or f.get("net_income"), f.get("income_tax")
    stopped = helpers.get("discontinued")
    simple = (whole or not minority) and not (stopped and stopped.value)
    if "pretax_income" not in f and income and tax and simple:
        f["pretax_income"] = _calculated(
            income.value + tax.value, "Net income plus income tax", income, tax
        )
    if "revenue" in f and "cost_of_revenue" in f:
        value, filed = f["revenue"].value - f["cost_of_revenue"].value, f.get("gross_profit")
        # Some companies' own label leaves out part of revenue, such as membership fees.
        if not filed or abs(filed.value - value) > 0.01 * abs(f["revenue"].value):
            f["gross_profit"] = _calculated(
                value, "Revenue minus cost of revenue", f["revenue"], f["cost_of_revenue"]
            )
            if filed:
                note = "The company labelled a different figure as gross profit"
                f["gross_profit"] = replace(
                    f["gross_profit"], original_value=filed.value,
                    notes=(*f["gross_profit"].notes, note),
                )  # fmt: skip
    whole, minority = helpers.get("equity_all"), helpers.get("equity_minority")
    if "equity" not in f and whole and minority:
        f["equity"] = _calculated(
            whole.value - minority.value,
            "Total equity minus the share belonging to minority owners", whole, minority,
        )  # fmt: skip
    if "total_liabilities" not in f and "total_assets" in f and (whole or "equity" in f):
        parts = [f["total_assets"], whole or f["equity"]]
        method = "Total assets minus equity"
        if redeemable := helpers.get("equity_temporary"):
            parts.append(redeemable)
            method += " and redeemable equity"
        f["total_liabilities"] = _calculated(
            parts[0].value - sum(p.value for p in parts[1:]), method, *parts
        )
    _check_balance(f, whole)
    for name, (first, second, method) in SUMS.items():
        if name not in f and helpers.get(first) and helpers.get(second):
            a, b = helpers[first], helpers[second]
            f[name] = _calculated(a.value + b.value, method, a, b)
    _add_debt(f, helpers)
    if "operating_cash_flow" in f and "capital_spending" in f:
        f["free_cash_flow"] = _calculated(
            f["operating_cash_flow"].value - f["capital_spending"].value,
            "Cash from operations minus capital spending",
            f["operating_cash_flow"], f["capital_spending"],
        )  # fmt: skip


def _add_debt(f: dict[str, Figure], helpers: dict[str, Figure | None]) -> None:
    """Total debt, only when every piece is known. Leases are not included.

    Two traps: a company that can refinance may list debt due soon as long-term, so adding
    it again would count it twice (McDonald's); and debt due soon may be missing from the
    SEC's data, so the total would be too small (Caterpillar).
    """
    long, borrowed = f.get("long_term_debt"), helpers.get("borrowings")
    paper, maturing = helpers.get("commercial_paper"), helpers.get("maturing")
    every = helpers.get("all_long_term_debt")
    if long and every and abs(every.value - long.value) <= 0.001 * abs(long.value):
        moved = [p for p in (maturing, paper) if p and p.value]
        if moved and not borrowed and "short_term_debt" not in f:
            if maturing in moved and "total_debt" not in f:
                f["total_debt"] = replace(
                    _calculated(long.value, "Long-term debt, which already includes debt due "
                                "within a year that the company can refinance", long),
                )  # fmt: skip
            return
    if "short_term_debt" not in f:
        due = maturing or helpers.get("maturing_principal")
        parts = [p for p in (borrowed or paper, due) if p]
        if due:
            method = "Short-term borrowings plus long-term debt due within a year"
            if len(parts) == 1:
                method = "Long-term debt due within a year; no short-term borrowings were found"
            if due is not maturing:
                method += " (principal, from the repayment schedule)"
            f["short_term_debt"] = _calculated(sum(p.value for p in parts), method, *parts)
        elif parts:
            return  # debt due soon is missing, so a total would be too small
    if "total_debt" in f or not long:
        return
    if short := f.get("short_term_debt"):
        f["total_debt"] = _calculated(
            short.value + long.value, "Debt due within a year plus long-term debt", short, long
        )
    else:
        total = _calculated(long.value, "Long-term debt only", long)
        note = "The SEC's data lists no debt due within a year"
        f["total_debt"] = replace(total, notes=(*total.notes, note))


def _check_balance(f: dict[str, Figure], whole: Figure | None) -> None:
    """Say so when a later restatement touched only part of a balance sheet."""
    parts = [f.get("total_assets"), f.get("total_liabilities"), whole or f.get("equity")]
    if not all(parts) or "equity" not in f or not any(p.earlier for p in parts):
        return
    gap = parts[0].value - parts[1].value - parts[2].value
    if abs(gap) > 0.01 * abs(parts[0].value):
        note = "Only part of this balance sheet was restated later, so it does not add up"
        for name in ("total_assets", "total_liabilities", "equity"):
            f[name] = replace(f[name], notes=(*f[name].notes, note))


def _fix_share_scale(period: Period) -> None:
    """Some filings give shares "in millions" but leave out the millions.

    Net income divided by earnings per share is an independent estimate of the share count.
    """
    f = period.figures
    shares, eps, income = f.get("shares_diluted"), f.get("eps_diluted"), f.get("net_income")
    if not (shares and eps and income and shares.value > 0 and eps.value and income.value):
        return
    ratio = income.value / eps.value / shares.value
    for scale, word in ((1e3, "thousands"), (1e6, "millions")):
        if 0.9 < ratio / scale < 1.1:
            f["shares_diluted"] = replace(
                shares, value=shares.value * scale, basis="calculated",
                original_value=shares.value,
                method=f"Filed as {shares.value:,g}, which is in {word}. Checked against "
                "net income divided by earnings per share",
                earlier=tuple(replace(v, value=v.value * scale) for v in shares.earlier
                              if 0.5 < v.value / shares.value < 2),
            )  # fmt: skip


def _splits(facts: Facts) -> list[tuple[str, float]]:
    """(date first reported, ratio) for splits visible as restated share counts."""
    line = next(x for x in LINES if x.id == "shares_diluted")
    seen: dict[str, float] = {}
    for tag in line.tags:
        for versions in facts.series(line, tag).values():
            for old, new in zip(versions, versions[1:], strict=False):
                if old.value <= 0 or new.value <= 0:
                    continue
                ratio = new.value / old.value
                size = max(ratio, 1 / ratio)
                match = next((s for s in SPLITS if abs(size / s - 1) < 0.01), None)
                if match:
                    seen.setdefault(new.filed_on, match if ratio > 1 else 1 / match)
    events: list[tuple[str, float]] = []
    for day in sorted(seen):
        # Each later report restates more old periods for the same split.
        recent = events and events[-1][1] == seen[day] and _days(events[-1][0], day) < 800
        if not recent:
            events.append((day, seen[day]))
    return events


def _known_splits(conn: sqlite3.Connection, company_id: int, as_of: str | None) -> list:
    """Splits from the price source, dated to the day they took effect."""
    rows = conn.execute(
        "SELECT effective_on, ratio FROM corporate_actions WHERE kind = 'split' "
        "AND detail IS NULL AND effective_on <= ? AND security_id = "
        "(SELECT min(id) FROM securities WHERE company_id = ?) ORDER BY effective_on",
        (as_of or date.today().isoformat(), company_id),
    )
    return [(r["effective_on"], float(split_ratio(r["ratio"]))) for r in rows]


def _merge_splits(
    known: list[tuple[str, float]], seen: list[tuple[str, float]]
) -> list[tuple[str, float]]:
    """One entry per split. Reports show a split up to about a year after it took effect."""
    merged, left = list(known), list(known)
    for day, ratio in seen:
        twin = next((k for k in left if abs(k[1] / ratio - 1) < 0.02
                     and k[0] <= day and _days(k[0], day) < 500), None)  # fmt: skip
        if twin:
            left.remove(twin)
        else:
            merged.append((day, ratio))
    return sorted(merged)


def _adjust_for_splits(periods: list[Period], splits: list[tuple[str, float]]) -> None:
    """Restate a per-share figure last filed before a split. What was filed is kept."""
    for period in periods:
        for name in ("eps_diluted", "shares_diluted"):
            figure = period.figures.get(name)
            later = [(d, r) for d, r in splits if figure and figure.filed_on < d]
            if not later:
                continue
            ratio = math.prod(r for _, r in later)
            text = " and ".join(f"{r:g}-for-1" if r > 1 else f"1-for-{1 / r:g}" for _, r in later)
            method = f"Filed before a {text} split, so restated to match today's shares"
            if figure.method:
                method = f"{figure.method}. {method}"
            period.figures[name] = replace(
                figure,
                value=figure.value * ratio if name == "shares_diluted" else figure.value / ratio,
                basis="calculated",
                method=method,
                original_value=(
                    figure.value if figure.original_value is None else figure.original_value
                ),
            )


def _fill(facts: Facts, period: Period) -> Period:
    for line in LINES:
        if figure := _find(facts, line, period.start, period.end):
            period.figures[line.id] = figure
    helpers = {k: _find(facts, line, period.start, period.end) for k, line in HELPERS.items()}
    _fill_gaps(period, helpers)
    _fix_share_scale(period)
    return period


def annual(facts: Facts) -> list[Period]:
    periods = [
        _fill(facts, Period(start, end, f"Year ended {_pretty(end)}"))
        for start, end in _annual_periods(facts)
    ]
    _adjust_for_splits(periods, _merge_splits(facts.splits, _splits(facts)))
    return periods


# --- quarters ---


def _before(versions: list[Version], day: str) -> Version | None:
    return next((v for v in reversed(versions) if v.filed_on <= day), None)


def _subtract(
    facts: Facts, line: Line, year_start: str, previous_end: str, end: str
) -> Figure | None:
    """A quarter from two running totals, both taken as they stood when the later was first filed.

    Mixing an original total with a restated one would invent a difference.
    """
    for tag in line.tags:
        series = facts.series(line, tag)
        totals: dict[str, list[Version]] = {}
        for (s, e), versions in series.items():
            if s and e in (previous_end, end) and _near(s, year_start):
                totals[e] = versions
        if len(totals) < 2:
            continue
        later = totals[end][0]
        sooner = _before(totals[previous_end], later.filed_on)
        notes: tuple[str, ...] = ()
        if sooner is None:  # common in the first year after a company lists
            sooner = totals[previous_end][0]
            notes = ("The earlier total was first published in a later report",)
        if _figure(tag, totals[end]).value != later.value:
            notes += ("Based on the original report; the total was restated later",)
        return Figure(
            later.value - sooner.value, later.filed_on, later.form, later.url, tag, "calculated",
            f"Total to {_pretty(end)} minus total to {_pretty(previous_end)}", notes=notes,
        )  # fmt: skip
    return None


def quarterly(facts: Facts) -> list[Period]:
    years = _annual_periods(facts)
    cost_line = next(x for x in LINES if x.id == "cost_of_revenue")
    has_cost = [end for start, end in years if _find(facts, cost_line, start, end)]
    starts: dict[str, str | None] = {start: end for start, end in years}
    if years:
        starts[_next_day(years[-1][1])] = None  # the year in progress
    anchors = _anchor_periods(facts)
    periods: list[Period] = []
    for year_start, year_end in sorted(starts.items()):
        ends = {e for s, e in anchors if s and _near(s, year_start) and _days(s, e) < 300}
        if year_end:
            ends = {e for e in ends if e < year_end}
        ordered: list[str] = []
        for end in sorted(ends):
            if not ordered or _days(ordered[-1], end) > 60:
                ordered.append(end)
        if year_end and len(ordered) == 3:
            ordered.append(year_end)
        start = year_start
        for i, end in enumerate(ordered):
            # A gap means a quarter is missing, so the next one would cover too long.
            if not 75 <= _days(start, end) <= 125:
                break
            period = Period(start, end, f"Quarter ended {_pretty(end)}")
            helpers: dict[str, Figure | None] = {}
            for line in (*LINES, *HELPERS.values()):
                figure = _find(facts, line, start, end)
                if figure is None and line.adds_up and i > 0:
                    figure = _subtract(facts, line, year_start, ordered[i - 1], end)
                if line.id in HELPERS:
                    helpers[line.id] = figure
                elif figure:
                    period.figures[line.id] = figure
            # A cost figure found only in quarterly reports is usually one part of the total.
            nearest = year_end or years[-1][1]
            if years and nearest not in has_cost:
                period.figures.pop("cost_of_revenue", None)
            _fill_gaps(period, helpers)
            _fix_share_scale(period)
            periods.append(period)
            start = _next_day(end)
    _adjust_for_splits(periods, _merge_splits(facts.splits, _splits(facts)))
    return periods


# --- the whole answer ---


def _warnings(
    conn: sqlite3.Connection, company_id: int, periods: list[Period], kind: str, as_of: str | None
) -> list[str]:
    forms = ("10-K", "20-F", "40-F") if kind == "annual" else ("10-K", "10-Q")
    newest = conn.execute(
        f"SELECT form, filed_on, period_end FROM filings WHERE company_id = ? AND filed_on <= ? "
        f"AND form IN ({','.join('?' * len(forms))}) AND period_end IS NOT NULL "
        "ORDER BY period_end DESC, filed_on LIMIT 1",
        (company_id, as_of or "9999-12-31", *forms),
    ).fetchone()
    if not periods:
        return ["The SEC's data has no usable statements for these periods."]
    if (
        newest
        and newest["period_end"] > periods[-1].end
        and not _near(newest["period_end"], periods[-1].end, 10)
    ):
        return [
            f"A {newest['form']} for {_pretty(newest['period_end'])} was filed on "
            f"{_pretty(newest['filed_on'])}, but the SEC's data does not include its figures. "
            f"The latest shown here ends {_pretty(periods[-1].end)}."
        ]
    return []


def statements(
    conn: sqlite3.Connection, company_id: int, kind: str = "annual", as_of: str | None = None
) -> dict:
    facts = Facts(conn, company_id, as_of)
    periods = annual(facts) if kind == "annual" else quarterly(facts)
    return {
        "currency": facts.currency,
        "kind": kind,
        "as_of": as_of,
        "lines": [{"id": x.id, "label": x.label, "statement": x.statement, "unit": x.unit}
                  for x in LINES],
        "periods": [asdict(p) for p in reversed(periods)],
        "warnings": _warnings(conn, company_id, periods, kind, as_of),
    }  # fmt: skip
