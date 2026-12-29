"""The only way Almanac downloads anything.

Each source has a policy: which hosts, how fast, and how large an answer may be.
Redirects are refused, so a contact email or key can only reach the host it was meant for.
"""

import gzip
import json
import logging
import sqlite3
import threading
import time
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from urllib.parse import urlsplit

from .. import db, storage
from ..config import Config

MB = 1024**2
TIMEOUT_SECONDS = 30
ATTEMPTS = 4
LONGEST_WAIT = 60.0
UP_TO_DATE = "Already up to date; nothing was downloaded."
log = logging.getLogger("almanac")


class SourceError(RuntimeError):
    """A download failed; the message is safe to show to the user."""


class NoDataError(SourceError):
    """The source works, but has nothing for this request."""


@dataclass
class Policy:
    source_id: str
    label: str
    hosts: frozenset[str]
    seconds_between: float
    max_bytes: int = 60 * MB
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _next_at: float = field(default=0.0, repr=False)

    def wait_turn(self) -> None:
        """Requests queue here, so the limit holds even when two pages ask at once."""
        with self._lock:
            now = time.monotonic()
            turn = max(now, self._next_at)
            self._next_at = turn + self.seconds_between
        if turn > now:
            time.sleep(turn - now)


# Half of each published limit, to stay a polite guest.
SEC = Policy("sec-edgar", "The SEC", frozenset({"data.sec.gov", "www.sec.gov"}), 0.2)
ALPACA = Policy("alpaca", "Alpaca", frozenset({"data.alpaca.markets"}), 0.6)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict[str, str]
    body: bytes


def _send(url: str, headers: dict[str, str], max_bytes: int) -> Reply:
    opener = urllib.request.build_opener(_NoRedirects)
    request = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(max_bytes + 1)
            return Reply(response.status, {k.lower(): v for k, v in response.headers.items()}, body)
    except urllib.error.HTTPError as error:
        with error:
            return Reply(error.code, {k.lower(): v for k, v in error.headers.items()}, b"")


def _unpack(reply: Reply, max_bytes: int) -> bytes:
    body = reply.body
    if reply.headers.get("content-encoding") == "gzip":
        # Limited while unpacking, so a tiny file cannot expand to fill memory.
        unpacker = zlib.decompressobj(wbits=31)
        body = unpacker.decompress(body, max_bytes + 1)
        if not unpacker.eof and len(body) <= max_bytes:
            raise gzip.BadGzipFile("incomplete")
    if len(body) > max_bytes:
        raise SourceError("The answer was larger than expected, so it was not used.")
    return body


def _retry_wait(reply: Reply | None, attempt: int) -> float:
    asked = (reply.headers.get("retry-after") or "") if reply else ""
    return min(float(asked), LONGEST_WAIT) if asked.isdigit() else 2.0**attempt


def get_json(
    config: Config,
    policy: Policy,
    url: str,
    headers: dict[str, str] | None = None,
    expected_bytes: int = 10 * MB,
    explain: Callable[[int], str | None] = lambda status: None,
):
    """Download one JSON document. Returns (data, bytes received)."""
    headers = {"Accept": "application/json", **(headers or {})}
    return _get(config, policy, url, headers, expected_bytes, explain, json.loads)


def get_bytes(
    config: Config,
    policy: Policy,
    url: str,
    headers: dict[str, str] | None = None,
    expected_bytes: int = 10 * MB,
    explain: Callable[[int], str | None] = lambda status: None,
) -> tuple[bytes, int]:
    """Download one document as it is. Returns (document, bytes received)."""
    return _get(config, policy, url, headers or {}, expected_bytes, explain, bytes)


def _get[T](
    config: Config,
    policy: Policy,
    url: str,
    headers: dict[str, str],
    expected_bytes: int,
    explain: Callable[[int], str | None],
    read: Callable[[bytes], T],
) -> tuple[T, int]:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in policy.hosts:
        raise SourceError(f"{policy.label} may not be reached at that address.")
    storage.require_space(config, expected_bytes)
    headers = {"Accept-Encoding": "gzip", **headers}
    problem = "did not answer"
    for attempt in range(ATTEMPTS):
        reply = None
        policy.wait_turn()
        try:
            reply = _send(url, headers, policy.max_bytes)
            if reply.status == 200:
                return read(_unpack(reply, policy.max_bytes)), len(reply.body)
            problem = f"answered with error {reply.status}"
        except (OSError, HTTPException, zlib.error):
            problem = "could not be reached, or the connection dropped"
        except ValueError:
            problem = "sent something that could not be read"
        if reply and reply.status != 200 and reply.status != 429 and reply.status < 500:
            break  # asking again would not help
        if attempt + 1 < ATTEMPTS:
            time.sleep(_retry_wait(reply, attempt))
    # The path only: query text is left out of logs.
    log.warning("%s %s: %s%s", policy.source_id, problem, parts.netloc, parts.path)
    advice = explain(reply.status) if reply else None
    if reply and reply.status == 404:
        raise NoDataError(advice or f"{policy.label} has nothing at that address.")
    raise SourceError(advice or f"{policy.label} {problem}. Your saved data has not changed.")


# --- bookkeeping ---


def now_text() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def is_fresh(conn: sqlite3.Connection, url: str, max_age: timedelta) -> bool:
    row = conn.execute("SELECT fetched_at FROM fetches WHERE url = ?", (url,)).fetchone()
    return bool(row) and datetime.now(UTC) - datetime.fromisoformat(row[0]) < max_age


def record_fetch(conn: sqlite3.Connection, policy: Policy, url: str, size: int) -> None:
    """Call in the same transaction that stores the data."""
    conn.execute(
        "INSERT OR REPLACE INTO fetches (url, source_id, fetched_at, bytes) VALUES (?, ?, ?, ?)",
        (url, policy.source_id, now_text(), size),
    )


def record_health(conn: sqlite3.Connection, policy: Policy, problem: str | None) -> None:
    if problem is None:
        conn.execute(
            "UPDATE sources SET status = 'active', last_success_at = ?, last_error = NULL "
            "WHERE id = ?",
            (now_text(), policy.source_id),
        )
    else:
        conn.execute("UPDATE sources SET last_error = ? WHERE id = ?", (problem, policy.source_id))


def run_job[T](config: Config, policy: Policy, job: str, work: Callable[[], tuple[T, str]]) -> T:
    """Record what ran, how it ended, and the health of its source."""
    with db.session(config.db_path) as conn:
        run_id = conn.execute(
            "INSERT INTO job_runs (job, started_at) VALUES (?, ?)", (job, now_text())
        ).lastrowid
    outcome, detail, health = "failed", "Stopped by an unexpected problem.", None
    try:
        result, detail = work()
        outcome = "success"
        return result
    except (SourceError, storage.StorageLimitError) as error:
        detail = str(error)
        if isinstance(error, SourceError) and not isinstance(error, NoDataError):
            health = detail
        raise
    finally:
        with db.session(config.db_path) as conn:
            conn.execute(
                "UPDATE job_runs SET finished_at = ?, outcome = ?, detail = ? WHERE id = ?",
                (now_text(), outcome, detail, run_id),
            )
            if (outcome == "success" and detail != UP_TO_DATE) or health:
                record_health(conn, policy, health)
