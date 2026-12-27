"""Reading a broker's CSV file. Brokers all use different columns and words, so this guesses,
shows its guess, and never drops a row without saying why.
"""

import csv
import hashlib
import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .ledger import KINDS

MAX_ROWS = 20_000
HEADER_SEARCH = 40  # brokers put account details above the table
FIELDS = {
    "date": "Date", "kind": "Type of entry", "ticker": "Ticker", "quantity": "Shares",
    "price": "Price per share", "amount": "Amount", "fees": "Fees", "commission": "Commission",
    "description": "Description",
}  # fmt: skip
NEEDED = ("date", "kind")
# Best name first.
ALIASES = {
    "date": ("trade date", "run date", "activity date", "transaction date", "date"),
    "kind": ("action", "transaction type", "trans code", "activity type", "type", "activity",
             "transaction"),
    "ticker": ("ticker", "symbol", "instrument", "security symbol", "ticker symbol"),
    "quantity": ("quantity", "shares", "qty", "units", "number of shares"),
    "price": ("price", "price per share", "share price", "unit price"),
    "amount": ("net amount", "amount", "total amount", "net cash", "total", "principal amount"),
    "fees": ("fees", "fees comm", "commissions and fees", "commission fees", "fee"),
    "commission": ("commission", "commissions"),
    "description": ("description", "transaction description", "investment name",
                    "security description", "name"),
}  # fmt: skip
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%b %d, %Y", "%Y/%m/%d",
                "%d/%m/%Y")  # fmt: skip
TICKER = re.compile(r"[A-Z][A-Z0-9]{0,7}(-[A-Z]{1,2})?")

# The first rule that matches wins, so the order matters.
SKIP = (
    (r"\bto (open|close)\b|\b(open|clos)ing transaction|\bexpir|\bassign|\bexercis"
     r"|^(bto|btc|sto|stc|oexp|oasgn)$", "Options are planned for M6."),
    (r"\bshort (sale|sell)|\bsell short|\bbuy to cover", "Short sales are not supported."),
    (r"\bcore account|\bsweep\b", "Cash moving inside the account changes nothing."),
    # "You bought ... exchange traded fund" is an ordinary purchase.
    (r"^(?!(you )?(bought|sold|buy|sell)\b).*(\bmerger|\bspin ?-?off|\bexchange\b|\bname change)",
     "Mergers and spin-offs are not supported yet. Enter the result by hand."),
)  # fmt: skip
RULES = (
    (r"^(you )?(bought|buy|purchased?)\b", "buy"),
    (r"^(you )?(sold|sell|sale)\b", "sell"),
    (r"\bfee\b|\bfees\b|\btax\b|\btaxes\b|^(dtax|afee|dfee|gold)$|\bcommission", "fee"),
    (r"\bdividend|\bdiv\b|^[a-z]?div$|\bdistribution|\bcap(ital)? gain", "dividend"),
    (r"\binterest\b|^int$|^slip$", "interest"),
    (r"\bsplit\b|^spl$", "split"),
    (r"\bbought\b|\bbuy\b|\bpurchase", "buy"),
    (r"\bsold\b|\bsell\b", "sell"),
    (r"\bwithdraw", "withdrawal"),
    (r"\bdeposit|\bcontribution|\bfunds received", "deposit"),
    (r"\btransfer|\bach\b|\bwire|\bmoneylink|\belectronic funds|\beft\b|\bjournal|^rtp$",
     "transfer"),
)  # fmt: skip


class ImportProblem(ValueError):
    """The file cannot be used. The message is safe to show."""


@dataclass
class Row:
    line: int
    status: str  # "new", "duplicate" or "skipped"
    reason: str | None = None
    kind: str | None = None
    day: str | None = None
    ticker: str | None = None
    quantity: Decimal | None = None
    price: Decimal | None = None
    amount: Decimal | None = None  # change in cash, fees included
    fees: Decimal = Decimal(0)
    key: str | None = None
    text: str = ""


def _plain(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower()).split())


def guess_columns(header: list[str]) -> dict[str, str]:
    names = {_plain(h): h for h in reversed(header) if h.strip()}
    return {field: names[found] for field, aliases in ALIASES.items()
            if (found := next((a for a in aliases if a in names), None))}  # fmt: skip


def read_table(text: str) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    """(column names, rows with their line number). Skips anything above the header."""
    text = text.lstrip("\ufeff")
    if text.startswith(("PK\x03\x04", "%PDF")) or "\x00" in text:
        raise ImportProblem("This is not a CSV file. In your broker's site, choose CSV when you "
                            "export your history.")  # fmt: skip
    for delimiter in ",;\t":
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        header: list[str] | None = None
        rows: list[tuple[int, dict[str, str]]] = []
        try:
            for cells in reader:
                cells = [c.strip() for c in cells]
                if header is None:
                    if reader.line_num > HEADER_SEARCH:
                        break
                    guess = guess_columns(cells)
                    if "date" in guess and len(guess) >= 3:
                        header = cells
                elif any(cells):
                    if len(rows) >= MAX_ROWS:
                        raise ImportProblem(f"The file has more than {MAX_ROWS:,} rows. Export a "
                                            "shorter period.")  # fmt: skip
                    row: dict[str, str] = {}
                    for name, cell in zip(header, cells, strict=False):
                        row.setdefault(name, cell)
                    rows.append((reader.line_num, row))
        except csv.Error as error:
            raise ImportProblem("The file could not be read as a table.") from error
        if header is not None:
            return [h for h in dict.fromkeys(header) if h], rows
    raise ImportProblem("No table with a date column was found. The first row of the table should "
                        "name its columns, such as Date, Action, Symbol, Quantity, Price and "
                        "Amount.")  # fmt: skip


def number(text: str) -> Decimal | None:
    """'$1,234.50', '(1,234.50)' and '-$3' are all understood. Anything else is None."""
    text = text.strip().replace("\u2212", "-")
    negative = text.startswith("(") and text.endswith(")")
    cleaned = re.sub(r"[$,\s()]", "", text)
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", cleaned):
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    return -abs(value) if negative else value


def _day(text: str, form: str) -> str | None:
    # "01/03/2026 as of 12/31/2025" means it took effect on the second date.
    text = re.split(r"\bas of\b", text)[-1].strip()
    text = re.sub(r"[T ]\d{1,2}:\d{2}.*$", "", text)
    try:
        return datetime.strptime(text, form).date().isoformat()
    except ValueError:
        return None


def _date_format(texts: list[str]) -> str:
    """The format that reads the most dates. A tie goes to the American order."""
    return max(DATE_FORMATS, key=lambda f: sum(_day(t, f) is not None for t in texts))


def tidy_ticker(text: str) -> str | None:
    """BRK.B, BRK/B and BRK B are all stored the SEC's way: BRK-B."""
    ticker = re.sub(r"[./ ]", "-", text.strip().upper())
    return ticker if TICKER.fullmatch(ticker) else None


def classify(action: str, quantity: Decimal | None) -> tuple[str | None, str | None]:
    """(kind, reason it is skipped). A transfer becomes a deposit or withdrawal by its sign."""
    text = " ".join(action.lower().split())
    for pattern, reason in SKIP:
        if re.search(pattern, text):
            return None, reason
    if "reinvest" in text:  # one line for the dividend, another for the shares it bought
        return ("buy" if quantity else "dividend"), None
    for pattern, kind in RULES:
        if re.search(pattern, text):
            return kind, None
    return None, "Almanac does not know this type of entry."


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding="ROUND_HALF_UP")


def _read(row: Row, cells: dict[str, str], columns: dict[str, str], form: str) -> Row:
    """Fills in one row, or sets why it is skipped."""

    def cell(field: str) -> str:
        return cells.get(columns.get(field, ""), "")

    def skip(reason: str) -> Row:
        row.status, row.reason = "skipped", reason
        return row

    row.text = " · ".join(t for t in (cell("kind"), cell("description")) if t)[:120]
    row.day = _day(cell("date"), form)
    if row.day is None:
        return skip("There is no date that can be read.")
    if row.day > date.today().isoformat():
        return skip("The date is in the future.")
    numbers = {}
    for name in ("quantity", "price", "amount", "fees", "commission"):
        numbers[name] = number(cell(name))
        if numbers[name] is None and re.search(r"\d", cell(name)):
            return skip(f"The {FIELDS[name].lower()} cannot be read: {cell(name)[:30]}")
    quantity, price, amount = numbers["quantity"], numbers["price"], numbers["amount"]
    row.fees = abs(numbers["fees"] or Decimal(0)) + abs(numbers["commission"] or Decimal(0))
    kind, reason = classify(cell("kind") or cell("description"), quantity)
    if kind is None:
        return skip(reason or "")
    raw_ticker = cell("ticker").strip("- ")
    row.ticker = tidy_ticker(raw_ticker) if raw_ticker else None
    if kind == "transfer":
        if quantity and raw_ticker:
            return skip("Shares moved in or out. Enter a purchase with the original date and "
                        "cost.")  # fmt: skip
        kind = "deposit" if (amount or 0) >= 0 else "withdrawal"
    assert kind in KINDS
    row.kind = kind
    if kind in ("buy", "sell", "split"):
        if row.ticker is None:
            return skip("There is no ticker Almanac can use." if not raw_ticker
                        else f"{raw_ticker[:20]} is not a share or fund ticker.")  # fmt: skip
        if not quantity:
            return skip("The number of shares is missing.")
        if kind == "split":
            row.quantity, row.amount, row.fees = quantity, Decimal(0), Decimal(0)
            return row
        row.quantity = abs(quantity)
        row.price = abs(price) if price else None
        fees = row.fees if kind == "buy" else -row.fees
        expected = cents(row.quantity * row.price + fees) if row.price else None
        total = abs(amount) if amount else expected
        if total is None:
            return skip("Both the price and the amount are missing.")
        if expected is not None and abs(total - expected) > max(Decimal(1), expected / 100):
            return skip("The amount does not match shares times price, so one of them is wrong.")
        row.amount = -total if kind == "buy" else total
        return row
    if not amount:
        return skip("The amount is missing or zero.")
    row.fees = Decimal(0)
    signs = {"deposit": abs(amount), "withdrawal": -abs(amount), "fee": -abs(amount)}
    row.amount = signs.get(kind, amount)
    if kind in ("deposit", "withdrawal", "fee", "interest"):
        row.ticker = None
    return row


def _key(row: Row, copy: int) -> str:
    """The same trade in two overlapping files gets the same key. Two equal trades do not."""
    values = (row.kind, row.day, row.ticker, row.quantity, row.amount)
    text = "|".join(str(v.normalize()) if isinstance(v, Decimal) else str(v) for v in values)
    return hashlib.sha256(f"1|{text}|{copy}".encode()).hexdigest()


def read_file(text: str, chosen: dict[str, str] | None = None) -> dict:
    """{"header", "columns", "rows"}. `chosen` replaces the guessed columns."""
    header, table = read_table(text)
    columns = guess_columns(header) if chosen is None else {
        f: c for f, c in chosen.items() if f in FIELDS and c in header}  # fmt: skip
    if missing := [FIELDS[f].lower() for f in NEEDED if f not in columns]:
        problem = f"Choose the column that holds the {' and the '.join(missing)}."
        return {"header": header, "columns": columns, "rows": [], "problem": problem}
    form = _date_format([cells.get(columns["date"], "") for _, cells in table])
    seen: Counter[str] = Counter()
    rows = []
    for line, cells in table:
        row = _read(Row(line, "new"), cells, columns, form)
        if row.status == "new":
            base = _key(row, 0)
            row.key = _key(row, seen[base])
            seen[base] += 1
        rows.append(row)
    return {"header": header, "columns": columns, "rows": rows, "problem": None}
