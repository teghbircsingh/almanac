"""Saving and loading portfolios. Every change is replayed, so entries always make sense."""

import sqlite3
from decimal import Decimal
from fractions import Fraction

from .. import prices
from ..ingest import alpaca
from . import imports
from .imports import cents
from .ledger import Book, Entry, LedgerError, Split

ENTRIES = """
SELECT t.id, t.kind, t.occurred_on AS day, t.security_id, t.quantity, t.price, t.amount, t.fees,
    t.note, t.import_id,
    (SELECT ticker FROM ticker_history h WHERE h.security_id = t.security_id
     ORDER BY valid_to IS NULL DESC, valid_from DESC LIMIT 1) AS ticker
FROM transactions t WHERE portfolio_id = ? ORDER BY occurred_on, id
"""


class PortfolioError(ValueError):
    """A request that cannot be done. The message is safe to show."""


def get(conn: sqlite3.Connection, portfolio_id: int) -> dict | None:
    row = conn.execute(
        "SELECT p.*, (SELECT count(*) FROM transactions WHERE portfolio_id = p.id) AS entries "
        "FROM portfolios p WHERE id = ?", (portfolio_id,),
    ).fetchone()  # fmt: skip
    return {**dict(row), "tracks_cash": bool(row["tracks_cash"])} if row else None


def list_all(conn: sqlite3.Connection) -> list[dict]:
    ids = conn.execute("SELECT id FROM portfolios ORDER BY archived_at IS NOT NULL, id").fetchall()
    return [found for r in ids if (found := get(conn, r["id"]))]


def rows(conn: sqlite3.Connection, portfolio_id: int) -> list[sqlite3.Row]:
    return conn.execute(ENTRIES, (portfolio_id,)).fetchall()


def to_entry(row: sqlite3.Row) -> Entry:
    return Entry(row["id"], row["kind"], row["day"], Fraction(row["amount"]), row["security_id"],
                 Fraction(row["quantity"] or 0), Fraction(row["fees"]))  # fmt: skip


def splits(conn: sqlite3.Connection, securities: set[int]) -> list[Split]:
    """Splits up to the newest price we hold. A later one has not affected any price yet."""
    found = []
    for security_id in sorted(securities):
        for r in conn.execute(
            "SELECT effective_on, ratio FROM corporate_actions WHERE security_id = ? "
            "AND kind = 'split' AND source_id = 'alpaca' AND effective_on <= (SELECT max(day) "
            "FROM prices_daily WHERE security_id = ? AND source_id = 'alpaca')",
            (security_id, security_id),
        ):
            found.append(Split(security_id, r["effective_on"], prices.split_ratio(r["ratio"])))
    return found


def book(conn: sqlite3.Connection, portfolio: dict, entries: list[Entry]) -> Book:
    used = {e.security_id for e in entries if e.security_id is not None}
    return Book(entries, splits(conn, used), portfolio["tracks_cash"])


def problem(conn: sqlite3.Connection, portfolio_id: int) -> LedgerError | None:
    """Why the entries contradict each other, if they do."""
    portfolio = get(conn, portfolio_id)
    try:
        book(conn, portfolio, [to_entry(r) for r in rows(conn, portfolio_id)]).advance()
    except LedgerError as error:
        return error
    return None


def security(conn: sqlite3.Connection, ticker: str) -> int:
    """The share or fund behind a ticker. An unknown one is remembered, so prices can follow."""
    found = conn.execute(
        "SELECT security_id FROM ticker_history WHERE ticker = ? AND valid_to IS NULL", (ticker,)
    ).fetchone()
    if found:
        return found[0]
    if ticker == alpaca.MARKET_FUND[0]:
        security_id, _ = alpaca.market_security(conn)
    else:
        listed = conn.execute(
            "SELECT name, exchange FROM sec_listings WHERE ticker = ?", (ticker,)
        ).fetchone()
        security_id = conn.execute(
            "INSERT INTO securities (kind, name, exchange) VALUES ('other', ?, ?)",
            (listed["name"] if listed else ticker, listed["exchange"] if listed else None),
        ).lastrowid
    conn.execute(
        "INSERT OR REPLACE INTO ticker_history (ticker, security_id, valid_from) "
        "VALUES (?, ?, date('now'))", (ticker, security_id),
    )  # fmt: skip
    return security_id


def cash_change(kind: str, quantity: Decimal | None, price: Decimal | None,
                amount: Decimal | None, fees: Decimal) -> Decimal:  # fmt: skip
    """What an entry typed by hand does to cash. People type plain amounts; the sign is ours."""
    if kind == "buy":
        return -cents(quantity * price + fees)
    if kind == "sell":
        return cents(quantity * price - fees)
    if kind == "split":
        return Decimal(0)
    return -amount if kind in ("withdrawal", "fee") else amount


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def save_entry(conn: sqlite3.Connection, portfolio_id: int, wanted: dict,
               entry_id: int | None = None) -> None:  # fmt: skip
    """Add an entry, or change one. Refused if it would make the history impossible."""
    broken_before = problem(conn, portfolio_id)
    ticker = wanted["ticker"]
    values = (
        security(conn, ticker) if ticker else None, wanted["kind"], wanted["day"],
        _text(wanted["quantity"]), _text(wanted["price"]),
        _text(cash_change(wanted["kind"], wanted["quantity"], wanted["price"], wanted["amount"],
                          wanted["fees"])),
        _text(wanted["fees"]), wanted["note"],
    )  # fmt: skip
    if entry_id is None:
        conn.execute(
            "INSERT INTO transactions (security_id, kind, occurred_on, quantity, price, amount, "
            "fees, note, portfolio_id) VALUES (?,?,?,?,?,?,?,?,?)", (*values, portfolio_id),
        )  # fmt: skip
    elif not conn.execute(
        "UPDATE transactions SET security_id = ?, kind = ?, occurred_on = ?, quantity = ?, "
        "price = ?, amount = ?, fees = ?, note = ? WHERE id = ? AND portfolio_id = ?",
        (*values, entry_id, portfolio_id),
    ).rowcount:
        raise PortfolioError("That entry no longer exists.")
    _refuse_new_problem(conn, portfolio_id, broken_before)


def _refuse_new_problem(
    conn: sqlite3.Connection, portfolio_id: int, before: LedgerError | None
) -> None:
    # A history that was already broken may be repaired one step at a time.
    after = problem(conn, portfolio_id)
    if after and not before:
        raise PortfolioError(f"{after} Nothing was changed.")


def delete_entry(conn: sqlite3.Connection, portfolio_id: int, entry_id: int) -> None:
    before = problem(conn, portfolio_id)
    if not conn.execute("DELETE FROM transactions WHERE id = ? AND portfolio_id = ?",
                        (entry_id, portfolio_id)).rowcount:  # fmt: skip
        raise PortfolioError("That entry no longer exists.")
    _refuse_new_problem(conn, portfolio_id, before)


def import_rows(conn: sqlite3.Connection, portfolio_id: int, file_name: str, text: str,
                columns: dict[str, str] | None) -> dict:  # fmt: skip
    """Reads the file and saves its new rows. For a preview, the caller rolls back."""
    before = problem(conn, portfolio_id)
    found = imports.read_file(text, columns)
    known = {r[0] for r in conn.execute(
        "SELECT import_key FROM transactions WHERE portfolio_id = ? AND import_key IS NOT NULL",
        (portfolio_id,))}  # fmt: skip
    typed = {}  # entries typed by hand, which a file may repeat
    for r in rows(conn, portfolio_id):
        if r["import_id"] is None:
            same = (r["kind"], r["day"], r["ticker"], Fraction(r["quantity"] or 0),
                    Fraction(r["amount"]))  # fmt: skip
            typed[same] = typed.get(same, 0) + 1
    new_tickers = {}
    import_id = None
    for row in found["rows"]:
        if row.status != "new":
            continue
        same = (row.kind, row.day, row.ticker, Fraction(row.quantity or 0), Fraction(row.amount))
        if row.key in known:
            row.status, row.reason = "duplicate", "Already imported."
            continue
        if typed.get(same):
            typed[same] -= 1
            row.status, row.reason = "duplicate", "Same as an entry you typed."
            continue
        if import_id is None:
            import_id = conn.execute(
                "INSERT INTO portfolio_imports (portfolio_id, file_name) VALUES (?, ?)",
                (portfolio_id, file_name),
            ).lastrowid
        if row.ticker and row.ticker not in new_tickers:
            new_tickers[row.ticker] = not conn.execute(
                "SELECT 1 FROM ticker_history WHERE ticker = ? AND valid_to IS NULL", (row.ticker,)
            ).fetchone()
        conn.execute(
            "INSERT INTO transactions (portfolio_id, security_id, kind, occurred_on, quantity, "
            "price, amount, fees, import_key, import_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (portfolio_id, security(conn, row.ticker) if row.ticker else None, row.kind, row.day,
             _text(row.quantity), _text(row.price), _text(row.amount), _text(row.fees), row.key,
             import_id),
        )  # fmt: skip
    after = None if before else problem(conn, portfolio_id)
    counts = {s: sum(r.status == s for r in found["rows"]) for s in ("new", "duplicate", "skipped")}
    advice = (
        f"{after} The file probably starts after your first purchase. Add the earlier purchase by "
        "hand, then try again."
        if after else None
    )  # fmt: skip
    return {
        "header": found["header"], "columns": found["columns"],
        "problem": found["problem"] or advice, "counts": counts,
        "new_tickers": sorted(t for t, new in new_tickers.items() if new),
        "rows": [
            {"line": r.line, "status": r.status, "reason": r.reason, "kind": r.kind, "day": r.day,
             "ticker": r.ticker, "quantity": _text(r.quantity), "price": _text(r.price),
             "amount": _text(r.amount), "fees": _text(r.fees), "text": r.text}
            for r in found["rows"]
        ],
    }  # fmt: skip


def list_imports(conn: sqlite3.Connection, portfolio_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT i.id, i.file_name, i.imported_at, count(t.id) AS entries FROM portfolio_imports i "
        "JOIN transactions t ON t.import_id = i.id WHERE i.portfolio_id = ? GROUP BY i.id "
        "ORDER BY i.id DESC", (portfolio_id,))]  # fmt: skip


def undo_import(conn: sqlite3.Connection, portfolio_id: int, import_id: int) -> None:
    before = problem(conn, portfolio_id)
    if not conn.execute("DELETE FROM transactions WHERE import_id = ? AND portfolio_id = ?",
                        (import_id, portfolio_id)).rowcount:  # fmt: skip
        raise PortfolioError("That import no longer exists.")
    conn.execute("DELETE FROM portfolio_imports WHERE id = ?", (import_id,))
    _refuse_new_problem(conn, portfolio_id, before)


def delete(conn: sqlite3.Connection, portfolio_id: int) -> None:
    if get(conn, portfolio_id)["entries"]:
        raise PortfolioError("Only an empty portfolio can be deleted. Archive this one instead.")
    conn.execute("DELETE FROM portfolio_imports WHERE portfolio_id = ?", (portfolio_id,))
    conn.execute("DELETE FROM portfolios WHERE id = ?", (portfolio_id,))
