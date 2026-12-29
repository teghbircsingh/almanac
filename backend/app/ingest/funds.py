"""What funds hold, from the reports they file with the SEC (form N-PORT).

A fund publishes the holdings of every third month, about 60 days later. The reports name companies
but not their tickers; `app/portfolio/names.py` matches the names.
"""

import json
import math
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import timedelta
from io import BytesIO
from xml.etree import ElementTree

from .. import db, storage
from ..config import Config
from . import sec
from .client import (
    MB,
    SEC,
    UP_TO_DATE,
    NoDataError,
    SourceError,
    get_bytes,
    get_json,
    is_fresh,
    now_text,
    record_fetch,
    run_job,
)

FUNDS_URL = "https://www.sec.gov/files/company_tickers_mf.json"
# The SEC's own feed of one fund's filings, newest first.
FEED_URL = (
    "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={key}&type=NPORT-P"
    "&dateb=&owner=include&count=10&output=atom"
)
FOLDER = re.compile(r"https://www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/")
LIST_AGE = timedelta(days=7)
REPORT_AGE = timedelta(hours=24)
MOST_INDUSTRIES = 40  # companies looked up in one go, about half a minute
NEEDS_EMAIL = (
    "The SEC's fund reports need a contact email. Add one in Settings, then try again. "
    "It is sent only to sec.gov."
)
NOT_FILED = (
    "This fund files no list of holdings that Almanac can read. Money market funds, for example, "
    "use another form."
)
SEVERAL = "The SEC lists several funds under this name and does not say which one the ticker is."
_loading = threading.Lock()


# --- reading a report ---


@dataclass(frozen=True)
class Report:
    series_id: str | None
    name: str
    period_end: str
    holdings: list[tuple[str, str, str | None, float]]  # name, kind, country, percent
    other: dict[str, float]


def _kind(asset: str, issuer: str) -> str:
    if asset in ("EC", "EP"):  # common and preferred shares, unless they are shares of a fund
        return "fund" if issuer in ("RF", "PF") else "share"
    if asset in ("STIV", "RA"):
        return "cash"
    if asset in ("DBT", "LON", "SN") or asset.startswith("ABS"):
        return "bond"
    return "derivative" if asset.startswith("D") else "other"


def _tag(element: ElementTree.Element) -> str:
    return element.tag.rpartition("}")[2]


def _tree(document: bytes):
    """Element by element, so a long report does not fill the memory."""
    if b"<!DOCTYPE" in document[:4000] or b"<!ENTITY" in document:
        raise SourceError("The SEC sent a document in an unexpected form, so it was not used.")
    try:
        for _, element in ElementTree.iterparse(BytesIO(document)):
            yield element
    except ElementTree.ParseError as error:
        raise SourceError("The SEC sent a document that could not be read.") from error


def read_report(document: bytes) -> Report:
    about: dict[str, str] = {}
    holdings, other = [], {}
    for element in _tree(document):
        tag = _tag(element)
        if tag in ("regName", "seriesName", "seriesId", "repPdDate"):
            about[tag] = (element.text or "").strip()
        if tag != "invstOrSec":
            continue
        row = {_tag(e): (e.text or "").strip() for e in element}
        for e in element:  # an unusual type is written as an attribute instead
            row |= {k: v for k, v in e.attrib.items() if k in ("assetCat", "issuerCat")}
        element.clear()
        try:
            percent = float(row["pctVal"])
        except (KeyError, ValueError) as error:
            raise SourceError("A holding in the fund's report has no size.") from error
        if not math.isfinite(percent):
            raise SourceError("A holding in the fund's report has no size.")
        if row.get("payoffProfile") == "Short":
            percent = -abs(percent)
        kind = _kind(row.get("assetCat", ""), row.get("issuerCat", ""))
        name = row.get("name") or row.get("title") or ""
        if kind in ("share", "fund"):
            holdings.append((name or "Not named", kind, row.get("invCountry") or None, percent))
        else:
            other[kind] = other.get(kind, 0.0) + percent
    if not sec._is_date(about.get("repPdDate")) or not (holdings or other):
        raise SourceError("The SEC changed the layout of its fund reports.")
    named = about.get("seriesName", "")
    series = about.get("seriesId", "")
    return Report(
        series if re.fullmatch(r"S\d{9}", series) else None,
        named if named and named != "N/A" else about.get("regName") or "Unnamed fund",
        about["repPdDate"], holdings, other,
    )  # fmt: skip


def read_feed(document: bytes) -> list[dict]:
    """The filings to read: the newest report, and corrections filed after it."""
    found, entry = [], {}
    for element in _tree(document):
        tag, text = _tag(element), (element.text or "").strip()
        if tag in ("accession-number", "filing-date", "filing-href", "filing-type"):
            entry[tag] = text
        elif tag == "entry":
            folder = FOLDER.match(entry.get("filing-href", ""))
            if entry.get("filing-type") in ("NPORT-P", "NPORT-P/A"):
                if not folder or not sec._is_date(entry.get("filing-date")):
                    raise SourceError("The SEC changed the layout of its list of filings.")
                found.append({"accession": entry["accession-number"],
                              "filed_on": entry["filing-date"], "folder": folder[0]})  # fmt: skip
                if entry["filing-type"] == "NPORT-P":
                    break
            entry = {}
    return found


# --- downloading ---


def _headers(conn: sqlite3.Connection) -> dict[str, str]:
    headers = sec._headers(conn)
    if "@" not in headers["User-Agent"]:
        raise NoDataError(NEEDS_EMAIL)
    return headers


def refresh_fund_list(config: Config) -> None:
    with db.session(config.db_path) as conn:
        if is_fresh(conn, FUNDS_URL, LIST_AGE):
            return
        headers = _headers(conn)
    data, size = get_json(config, SEC, FUNDS_URL, headers, expected_bytes=3 * MB)
    try:
        at = [data["fields"].index(name) for name in ("symbol", "cik", "seriesId")]
        rows = [(str(r[at[0]]).upper(), int(r[at[1]]), str(r[at[2]]))
                for r in data["data"] if r[at[0]]]  # fmt: skip
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise SourceError("The SEC changed the layout of its fund list.") from error
    if len(rows) < 1000:
        raise SourceError("The SEC's fund list looked incomplete, so the saved one was kept.")
    with db.session(config.db_path) as conn:
        conn.execute("DELETE FROM fund_listings")
        conn.executemany("INSERT OR IGNORE INTO fund_listings VALUES (?, ?, ?)", rows)
        record_fetch(conn, SEC, FUNDS_URL, size)


def _answer(conn: sqlite3.Connection, ticker: str, key: str | None, is_fund: bool,
            problem: str | None = None) -> None:  # fmt: skip
    conn.execute("INSERT OR REPLACE INTO fund_checks VALUES (?, ?, ?, ?, ?)",
                 (ticker, key, is_fund, problem, now_text()))  # fmt: skip


def _open(config: Config, ticker: str) -> str:
    with db.session(config.db_path) as conn:
        headers = _headers(conn)
        fund = conn.execute("SELECT series_id AS key FROM fund_listings WHERE ticker = ?",
                            (ticker,)).fetchone()  # fmt: skip
        listed = conn.execute("SELECT cik FROM sec_listings WHERE ticker = ?",
                              (ticker,)).fetchone()  # fmt: skip
        if not fund and not listed:
            _answer(conn, ticker, None, False, f"{ticker} is not on the SEC's current lists.")
            return f"{ticker}: not listed."
        # A few old funds, such as SPY, are a registrant of their own without a series.
        key = fund["key"] if fund else f"{listed['cik']:010d}"
        url = FEED_URL.format(key=key)
        if (
            is_fresh(conn, url, REPORT_AGE)
            and conn.execute("SELECT 1 FROM fund_checks WHERE ticker = ?", (ticker,)).fetchone()
        ):
            return UP_TO_DATE
    feed, size = get_bytes(config, SEC, url, headers, expected_bytes=MB)
    filings = read_feed(feed)
    new = []
    for filing in filings:
        with db.session(config.db_path) as conn:
            if conn.execute("SELECT 1 FROM fund_reports WHERE accession = ?",
                            (filing["accession"],)).fetchone():  # fmt: skip
                continue
        where = f"{filing['folder']}primary_doc.xml"
        document, received = get_bytes(config, SEC, where, headers, expected_bytes=25 * MB)
        size += received
        report = read_report(document)
        if fund and report.series_id != key:
            raise SourceError("The SEC answered about a different fund, so it was not used.")
        if not fund and report.series_id:
            with db.session(config.db_path) as conn:
                _answer(conn, ticker, None, True, SEVERAL)
            return f"{ticker}: several funds."
        new.append((filing, report))
    with db.session(config.db_path) as conn:
        for filing, report in new:
            report_id = conn.execute(
                "INSERT INTO fund_reports (fund_key, accession, name, period_end, filed_on, url, "
                "other_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, filing["accession"], report.name, report.period_end, filing["filed_on"],
                 f"{filing['folder']}{filing['accession']}-index.htm", json.dumps(report.other)),
            ).lastrowid  # fmt: skip
            conn.executemany(
                "INSERT INTO fund_holdings VALUES (?, ?, ?, ?, ?, ?)",
                [(report_id, i, *row) for i, row in enumerate(report.holdings)],
            )
        if filings:
            _answer(conn, ticker, key, True)
        else:  # nothing under a company's own number means that it is an ordinary company
            _answer(conn, ticker, None, bool(fund), NOT_FILED if fund else None)
        record_fetch(conn, SEC, url, size)
    return f"{ticker}: {len(new)} new reports."


def open_many(config: Config, tickers: list[str]) -> list[str]:
    """Find out what each ticker is, and read the newest report of the funds. Returns problems."""
    problems = []
    with _loading:
        with db.session(config.db_path) as conn:
            _headers(conn)
        sec.refresh_listings(config)
        refresh_fund_list(config)
        for ticker in sorted(set(tickers)):
            try:
                run_job(config, SEC, "sec-fund",
                        lambda ticker=ticker: (None, _open(config, ticker)))  # fmt: skip
            except NoDataError as error:
                problems.append(f"{ticker}: {error}")
            except (SourceError, storage.StorageLimitError) as error:
                problems.append(f"Stopped at {ticker}: {error}")
                break
    return problems


def load_industries(config: Config, ciks: list[int]) -> int:
    """The SEC's industry code of each company. Returns how many were looked up."""

    def work() -> tuple[int, str]:
        with db.session(config.db_path) as conn:
            headers = sec._headers(conn)
        done = 0
        for cik in ciks[:MOST_INDUSTRIES]:
            url = sec.SUBMISSIONS_URL.format(cik=cik)
            try:
                about, _ = get_json(config, SEC, url, headers, expected_bytes=5 * MB)
                if int(about["cik"]) != cik:
                    raise SourceError("The SEC answered about a different company.")
                row = (about.get("sic") or None, about.get("sicDescription") or None)
            except NoDataError:
                row = (None, None)
            except (KeyError, TypeError, ValueError) as error:
                raise SourceError("The SEC changed the layout of its data.") from error
            with db.session(config.db_path) as conn:  # one by one, so a stop loses nothing
                conn.execute("INSERT OR REPLACE INTO company_industries VALUES (?, ?, ?, ?)",
                             (cik, *row, now_text()))  # fmt: skip
            done += 1
        return done, f"{done} industries."

    with _loading:
        return run_job(config, SEC, "sec-industries", work)
