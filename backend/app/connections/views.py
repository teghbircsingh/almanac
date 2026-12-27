"""Map layouts the user saved. They hold positions and choices, never figures."""

import json
import sqlite3

from pydantic import BaseModel, ConfigDict, Field, field_validator

MOST_VIEWS = 50


class Spot(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    x: float = Field(ge=-20_000, le=20_000)
    y: float = Field(ge=-20_000, le=20_000)


class ViewState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    center: str = Field(max_length=60)
    opened: list[str] = Field(default=[], max_length=60)
    hidden_types: list[str] = Field(default=[], max_length=20)
    direct_only: bool = False
    show_ended: bool = True
    sector: str = Field(default="", max_length=60)
    country: str = Field(default="", max_length=60)
    spots: dict[str, Spot] = Field(default={}, max_length=100)


class ViewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60)
    state: ViewState

    @field_validator("name")
    @classmethod
    def printable(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("Use ordinary characters only.")
        return value


def list_views(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM saved_views ORDER BY name COLLATE NOCASE")
    return [{"id": r["id"], "name": r["name"], "created_at": r["created_at"],
             "state": json.loads(r["state_json"])} for r in rows]  # fmt: skip


def save_view(conn: sqlite3.Connection, wanted: ViewRequest) -> str | None:
    """Returns the reason when it cannot be saved. An existing view is never replaced silently."""
    if conn.execute("SELECT 1 FROM saved_views WHERE name = ?", (wanted.name,)).fetchone():
        return "You already have a view with that name. Choose another, or delete it first."
    if conn.execute("SELECT count(*) FROM saved_views").fetchone()[0] >= MOST_VIEWS:
        return f"You can keep up to {MOST_VIEWS} views. Delete one first."
    conn.execute(
        "INSERT INTO saved_views (name, state_json) VALUES (?, ?)",
        (wanted.name, wanted.state.model_dump_json()),
    )
    return None


def delete_view(conn: sqlite3.Connection, view_id: int) -> bool:
    return conn.execute("DELETE FROM saved_views WHERE id = ?", (view_id,)).rowcount > 0
