"""Matches the company names in fund reports to the SEC's list, so one company counts once.

Fund reports carry no tickers. A name is matched only when exactly one listed company fits. When
two would fit, or none, the company keeps its own name and is counted apart.
"""

import re
import sqlite3
import unicodedata
from collections import OrderedDict
from functools import lru_cache

LEGAL = frozenset(
    "INC INCORPORATED CORP CORPORATION CO COS COMPANY COMPANIES LTD LIMITED PLC LLC LP SA NV AG SE "
    "THE ADR ADS".split()
)
LOOSE = frozenset("HOLDING HOLDINGS GROUP NEW COM".split())


@lru_cache(maxsize=60_000)
def keys(name: str) -> tuple[str, str]:
    """(strict, loose). Strict ignores legal forms, loose also words such as Group, and the order:
    the SEC writes "SCHWAB CHARLES CORP"."""
    text = unicodedata.normalize("NFKD", name.upper())
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("&", " AND ")
    text = re.sub(r"/\s*(THE|NEW|[A-Z]{2})\s*/?\s*$", " ", text.strip())  # "/DE/", "/The"
    text = re.sub(r"\b(CLASS|CL)\s+[A-Z]\s*$", " ", text.strip())
    words = re.sub(r"[^A-Z0-9 ]", " ", re.sub(r"['’.]", "", text)).split()
    strict = [w for w in words if w not in LEGAL]
    loose = [w for w in strict if w not in LOOSE]
    # Without spaces, "Amazon.com" equals "AMAZON COM" and "O'Reilly" equals "O REILLY".
    return "".join(strict or words), "".join(sorted(loose or strict or words))


class Names:
    def __init__(self, rows: list[tuple[int, str]]):
        self.strict: dict[str, set[int]] = {}
        self.loose: dict[str, set[int]] = {}
        for cik, name in rows:
            strict, loose = keys(name)
            self.strict.setdefault(strict, set()).add(cik)
            self.loose.setdefault(loose, set()).add(cik)

    def cik(self, name: str) -> int | None:
        strict, loose = keys(name)
        found = self.strict.get(strict) or self.loose.get(loose) or ()
        return next(iter(found)) if len(found) == 1 else None


_kept: OrderedDict[tuple, Names] = OrderedDict()  # building it takes a tenth of a second


def known_names(conn: sqlite3.Connection) -> Names:
    key = (conn.execute("PRAGMA database_list").fetchone()["file"], *conn.execute(
        "SELECT (SELECT count(*) || max(ticker) FROM sec_listings), (SELECT max(fetched_at) FROM "
        "fetches WHERE url LIKE '%company_tickers_exchange%'), (SELECT count(*) || max(id) FROM "
        "companies), (SELECT max(facts_updated_at) FROM companies)").fetchone())  # fmt: skip
    if key not in _kept:
        _kept[key] = Names([tuple(r) for r in conn.execute(
            "SELECT cik, name FROM sec_listings UNION SELECT cik, name FROM companies "
            "WHERE cik IS NOT NULL")])  # fmt: skip
        while len(_kept) > 3:
            _kept.popitem(last=False)
    return _kept[key]
