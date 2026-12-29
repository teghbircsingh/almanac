"""Valuation assumptions the user saved, with what they gave on that day."""

import json
import sqlite3

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .company import Changes, value_company

KEPT = ("type", "problem", "currency", "price", "unit", "rates", "scenarios", "shared", "yours")


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, max_length=60)
    changes: Changes = Changes()

    @field_validator("name")
    @classmethod
    def printable(cls, value: str | None) -> str | None:
        if value and not value.isprintable():
            raise ValueError("Use ordinary characters only.")
        return value or None


def _row(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "saved_at": row["saved_at"], "name": row["name"],
            "changes": json.loads(row["changes_json"]),
            "result": json.loads(row["result_json"])}  # fmt: skip


def saved(conn: sqlite3.Connection, company_id: int) -> list[dict]:
    """Newest first."""
    rows = conn.execute(
        "SELECT * FROM saved_valuations WHERE company_id = ? ORDER BY id DESC", (company_id,)
    )
    return [_row(r) for r in rows]


def one(conn: sqlite3.Connection, company_id: int, saved_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM saved_valuations WHERE id = ? AND company_id = ?",
                       (saved_id, company_id)).fetchone()  # fmt: skip
    return _row(row) if row else None


def save(conn: sqlite3.Connection, company_id: int, wanted: SaveRequest) -> bool:
    """The changes, and the answer they gave. Later filings change the answer, not this record."""
    value = value_company(conn, company_id, wanted.changes)
    if value is None:
        return False
    result = {k: value.get(k) for k in KEPT}
    if not value["problem"]:
        unit = value["unit"]
        result["worth"] = {name: [cell and cell[unit] for cell in row]
                           for name, row in value["results"].items()}  # fmt: skip
    changes = wanted.changes.model_dump(exclude_unset=True, exclude_none=True)
    conn.execute(
        "INSERT INTO saved_valuations (company_id, name, changes_json, result_json) "
        "VALUES (?, ?, ?, ?)",
        (company_id, wanted.name, json.dumps({k: v for k, v in changes.items() if v != {}}),
         json.dumps(result)),
    )  # fmt: skip
    return True


def delete(conn: sqlite3.Connection, company_id: int, saved_id: int) -> bool:
    return bool(conn.execute("DELETE FROM saved_valuations WHERE id = ? AND company_id = ?",
                             (saved_id, company_id)).rowcount)  # fmt: skip
