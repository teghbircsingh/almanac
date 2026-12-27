"""SEC EDGAR: who files under which ticker, their filings, and every reported number."""

import re
import sqlite3
import threading
from datetime import UTC, date, datetime, timedelta

from .. import __version__, db
from ..config import Config
from .client import (
    MB,
    SEC,
    UP_TO_DATE,
    NoDataError,
    SourceError,
    get_json,
    is_fresh,
    record_fetch,
    run_job,
)

LISTINGS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
LISTINGS_AGE = timedelta(hours=24)
COMPANY_AGE = timedelta(hours=6)

# Accounting labels only. The feed also carries fee tables and pay disclosures.
TAXONOMIES = ("us-gaap", "ifrs-full", "dei", "srt")
PERIODIC_FORMS = ("10-K", "10-Q", "20-F", "40-F", "10-KT", "10-QT")
NEEDS_EMAIL = (
    "The SEC's ticker list needs a contact email. Add one in Settings, then try again. "
    "It is sent only to sec.gov."
)
_loading = threading.Lock()  # one company at a time keeps two clicks from colliding


def _headers(conn: sqlite3.Connection) -> dict[str, str]:
    row = conn.execute("SELECT value FROM settings WHERE key = 'sec_contact_email'").fetchone()
    email = row[0] if row else ""
    return {"User-Agent": f"Almanac/{__version__} (personal research) {email}".strip()}


def _is_date(text: object) -> bool:
    try:
        return isinstance(text, str) and len(text) == 10 and bool(date.fromisoformat(text))
    except ValueError:
        return False


# --- tickers ---


def refresh_listings(config: Config) -> None:
    with db.session(config.db_path) as conn:
        if is_fresh(conn, LISTINGS_URL, LISTINGS_AGE):
            return
        headers = _headers(conn)
    if "@" not in headers["User-Agent"]:
        raise NoDataError(NEEDS_EMAIL)
    data, size = get_json(
        config,
        SEC,
        LISTINGS_URL,
        headers,
        expected_bytes=2 * MB,
        explain=lambda status: NEEDS_EMAIL if status == 403 else None,
    )
    try:
        at = {name: data["fields"].index(name) for name in ("cik", "name", "ticker", "exchange")}
        rows = [
            (str(r[at["ticker"]]).upper(), int(r[at["cik"]]), str(r[at["name"]]), r[at["exchange"]])
            for r in data["data"]
            if r[at["ticker"]]
        ]
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise SourceError("The SEC changed the layout of its ticker list.") from error
    if len(rows) < 1000:
        raise SourceError("The SEC's ticker list looked incomplete, so the saved one was kept.")
    with db.session(config.db_path) as conn:
        conn.execute("DELETE FROM sec_listings")
        conn.executemany("INSERT OR IGNORE INTO sec_listings VALUES (?, ?, ?, ?)", rows)
        record_fetch(conn, SEC, LISTINGS_URL, size)


def resolve(config: Config, text: str) -> tuple[int, str | None]:
    """A ticker, or the SEC's own company number (CIK), to (CIK, ticker)."""
    wanted = text.strip().upper().replace(".", "-")
    if re.fullmatch(r"\d{1,10}", wanted):
        return int(wanted), None
    if not re.fullmatch(r"[A-Z0-9-]{1,10}", wanted):
        raise NoDataError("Enter a ticker, such as AAPL.")
    refresh_listings(config)
    with db.session(config.db_path) as conn:
        row = conn.execute("SELECT cik FROM sec_listings WHERE ticker = ?", (wanted,)).fetchone()
    if row is None:
        raise NoDataError(f"{wanted} is not on the SEC's current ticker list.")
    return row[0], wanted


# --- one company ---


def _save_company(conn: sqlite3.Connection, cik: int, about: dict) -> int:
    conn.execute(
        "INSERT INTO companies (cik, name, sic_code, industry, fiscal_year_end) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT (cik) DO UPDATE SET name = excluded.name, "
        "sic_code = excluded.sic_code, industry = excluded.industry, "
        "fiscal_year_end = excluded.fiscal_year_end",
        (
            cik,
            about["name"],
            about.get("sic") or None,
            about.get("sicDescription") or None,
            about.get("fiscalYearEnd") or None,
        ),
    )
    return conn.execute("SELECT id FROM companies WHERE cik = ?", (cik,)).fetchone()[0]


def _save_ticker(
    conn: sqlite3.Connection, company_id: int, name: str, ticker: str, exchange: str | None
) -> None:
    """The SEC gives today's ticker only, so it is dated from the day we first saw it."""
    today = datetime.now(UTC).date().isoformat()
    current = conn.execute(
        "SELECT security_id, company_id FROM ticker_history JOIN securities ON id = security_id "
        "WHERE ticker = ? AND valid_to IS NULL",
        (ticker,),
    ).fetchone()
    if current and current["company_id"] == company_id:
        return
    if current and current["company_id"] is None:
        # You entered this ticker in a portfolio before downloading the company.
        conn.execute(
            "UPDATE securities SET company_id = ?, kind = 'stock', name = ?, exchange = ? "
            "WHERE id = ?",
            (company_id, name, exchange, current["security_id"]),
        )
        return
    if current:  # the ticker now belongs to someone else
        conn.execute(
            "UPDATE ticker_history SET valid_to = ? WHERE ticker = ? AND valid_to IS NULL",
            (today, ticker),
        )
    security_id = conn.execute(
        "INSERT INTO securities (company_id, kind, name, exchange) VALUES (?, 'stock', ?, ?)",
        (company_id, name, exchange),
    ).lastrowid
    conn.execute(
        "INSERT OR REPLACE INTO ticker_history (ticker, security_id, valid_from) VALUES (?, ?, ?)",
        (ticker, security_id, today),
    )


def _filing_url(cik: int, accession: str, document: str | None) -> str:
    folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}"
    if document and re.fullmatch(r"[\w./-]+", document):
        return f"{folder}/{document}"
    return f"{folder}/{accession}-index.htm"


def _save_filings(
    conn: sqlite3.Connection, company_id: int, cik: int, recent: dict, facts: list[tuple]
) -> dict[str, int]:
    """Save periodic reports plus any other filing that a number came from."""
    from_facts = {row[5]: (row[6], row[7]) for row in facts}
    rows = {
        accession: (company_id, accession, form, filed, None, _filing_url(cik, accession, None))
        for accession, (form, filed) in from_facts.items()
    }
    listed = zip(
        recent["accessionNumber"],
        recent["form"],
        recent["filingDate"],
        recent["reportDate"],
        recent["primaryDocument"],
        strict=True,
    )
    for accession, form, filed, period_end, document in listed:
        if accession in rows or form.removesuffix("/A") in PERIODIC_FORMS:
            url = _filing_url(cik, accession, document)
            rows[accession] = (company_id, accession, form, filed, period_end or None, url)
    conn.executemany(
        "INSERT INTO filings (company_id, accession, form, filed_on, period_end, url) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (accession) DO UPDATE SET "
        "period_end = COALESCE(excluded.period_end, period_end), "
        "url = CASE WHEN excluded.period_end IS NULL THEN url ELSE excluded.url END",
        rows.values(),
    )
    return dict(
        conn.execute("SELECT accession, id FROM filings WHERE company_id = ?", (company_id,))
    )


def read_facts(data: dict) -> tuple[list[tuple], int]:
    """Flatten the SEC's nested answer. Returns (rows, number of unusable entries)."""
    rows, skipped = [], 0
    for taxonomy in TAXONOMIES:
        for tag, concept in data["facts"].get(taxonomy, {}).items():
            for unit, entries in concept["units"].items():
                for e in entries:
                    value, start = e.get("val"), e.get("start", "")
                    usable = (
                        isinstance(value, int | float)
                        and _is_date(e.get("end"))
                        and _is_date(e.get("filed"))
                        and (start == "" or _is_date(start))
                        and e.get("accn")
                        and e.get("form")
                    )
                    if usable:
                        concept_key = (taxonomy, tag, unit)
                        rows.append(
                            (concept_key, start, e["end"], float(value), None)
                            + (e["accn"], e["form"], e["filed"])
                        )
                    else:
                        skipped += 1
    return rows, skipped


def _save_facts(
    conn: sqlite3.Connection, company_id: int, facts: list[tuple], filing_ids: dict[str, int]
) -> tuple[int, int]:
    """Returns (new, corrected). A restatement arrives in a new filing, so it is a new row.

    "Corrected" means the SEC now shows a different number for the same filing.
    """
    conn.executemany(
        "INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES (?, ?, ?)",
        {row[0] for row in facts},
    )
    concepts = {
        (r["taxonomy"], r["tag"], r["unit"]): r["id"]
        for r in conn.execute("SELECT * FROM concepts")
    }
    stored = {
        tuple(r)[:4]: r["value"]
        for r in conn.execute(
            "SELECT concept_id, period_end, period_start, filing_id, value FROM facts "
            "WHERE company_id = ?",
            (company_id,),
        )
    }
    new = corrected = 0
    changes = []
    for concept, start, end, value, _, accession, _, _ in facts:
        key = (concepts[concept], end, start, filing_ids[accession])
        if key not in stored:
            new += 1
        elif stored[key] != value:
            corrected += 1
        else:
            continue
        stored[key] = value
        changes.append((company_id, key[0], start, end, key[3], value))
    conn.executemany("INSERT OR REPLACE INTO facts VALUES (?, ?, ?, ?, ?, ?)", changes)
    return new, corrected


def load_company(config: Config, text: str) -> int:
    """Download one company's filings and numbers. Returns our company ID."""

    def work() -> tuple[int, str]:
        cik, ticker = resolve(config, text)
        facts_url, about_url = FACTS_URL.format(cik=cik), SUBMISSIONS_URL.format(cik=cik)
        with db.session(config.db_path) as conn:
            row = conn.execute("SELECT id FROM companies WHERE cik = ?", (cik,)).fetchone()
            if row and is_fresh(conn, facts_url, COMPANY_AGE):
                return row[0], UP_TO_DATE
            headers = _headers(conn)
        about, about_size = get_json(config, SEC, about_url, headers, expected_bytes=5 * MB)
        data, facts_size = get_json(
            config,
            SEC,
            facts_url,
            headers,
            expected_bytes=30 * MB,
            explain=lambda status: (
                "The SEC has no financial data for this company. Funds and some foreign "
                "companies do not report it."
                if status == 404
                else None
            ),
        )
        try:
            if int(data["cik"]) != cik or int(about["cik"]) != cik:
                raise SourceError("The SEC answered about a different company, so it was not used.")
            facts, skipped = read_facts(data)
            if not facts:
                raise NoDataError("The SEC has no usable financial data for this company.")
            with db.session(config.db_path) as conn:
                company_id = _save_company(conn, cik, about)
                exchanges = dict(zip(about["tickers"], about["exchanges"], strict=True))
                # First is the main share class; the rest are often preferred shares or notes.
                for symbol in dict.fromkeys([*about["tickers"][:1], *([ticker] if ticker else [])]):
                    exchange = exchanges.get(symbol)
                    _save_ticker(conn, company_id, about["name"], symbol, exchange)
                recent = about["filings"]["recent"]
                filing_ids = _save_filings(conn, company_id, cik, recent, facts)
                new, corrected = _save_facts(conn, company_id, facts, filing_ids)
                conn.execute(
                    "UPDATE companies SET facts_updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') "
                    "WHERE id = ?",
                    (company_id,),
                )
                record_fetch(conn, SEC, about_url, about_size)
                record_fetch(conn, SEC, facts_url, facts_size)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise SourceError("The SEC changed the layout of its data.") from error
        return company_id, (
            f"CIK {cik}: {new} new facts, {corrected} corrected by the SEC, {skipped} unusable."
        )

    with _loading:
        return run_job(config, SEC, "sec-company", work)
