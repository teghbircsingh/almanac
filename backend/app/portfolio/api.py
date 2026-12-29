"""Routes for the Portfolio page. They record what you did elsewhere and can trade nothing."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .. import db
from ..config import Config
from ..ingest import alpaca, funds
from . import store
from .imports import tidy_ticker
from .overlap_page import overlap_view, to_look_up, to_open, try_adding
from .risk_page import ratings, risk_view, stress_view
from .store import PortfolioError
from .view import view

GONE = "That portfolio does not exist."
Number = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=8)]
Signed = Annotated[Decimal, Field(max_digits=18, decimal_places=8)]
Fall = Annotated[float, Field(gt=0, le=1)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


def _plain_text(value: str | None) -> str | None:
    if value and not value.isprintable():
        raise ValueError("Use ordinary characters only.")
    return value or None


class NewPortfolio(Strict):
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["actual", "hypothetical", "research"]
    tracks_cash: bool = True

    _name = field_validator("name")(_plain_text)


class PortfolioChange(Strict):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    tracks_cash: bool | None = None
    archived: bool | None = None

    _name = field_validator("name")(_plain_text)


def _past_day(value: date) -> date:
    if value > date.today():
        raise ValueError("The date is in the future.")
    if value.year < 1950:
        raise ValueError("Check the year.")
    return value


class EntryRequest(Strict):
    kind: Literal["buy", "sell", "deposit", "withdrawal", "dividend", "interest", "fee", "split"]
    day: date
    ticker: str | None = Field(default=None, max_length=12)
    quantity: Signed | None = None
    price: Number | None = None
    amount: Number | None = None
    fees: Number = Decimal(0)
    note: str | None = Field(default=None, max_length=300)

    _day = field_validator("day")(_past_day)
    _note = field_validator("note")(_plain_text)

    @field_validator("ticker")
    @classmethod
    def known_shape(cls, value: str | None) -> str | None:
        if not value:
            return None
        if (ticker := tidy_ticker(value)) is None:
            raise ValueError("That does not look like a ticker.")
        return ticker

    @model_validator(mode="after")
    def complete(self) -> "EntryRequest":
        """Each kind needs its own fields. Fields it does not use are dropped."""
        trade = self.kind in ("buy", "sell")
        if self.kind in ("buy", "sell", "split", "dividend") and not self.ticker:
            raise ValueError("Enter a ticker.")
        if trade and not (self.quantity and self.quantity > 0 and self.price is not None):
            raise ValueError("Enter the number of shares and the price.")
        if self.kind == "split" and not self.quantity:
            raise ValueError("Enter how many extra shares you received.")
        if not trade and self.kind != "split" and not self.amount:
            raise ValueError("Enter an amount above zero.")
        if not trade:
            self.price, self.fees = None, Decimal(0)
            if self.kind != "split":
                self.quantity = None
        if trade or self.kind == "split":
            self.amount = None
        if self.kind in ("deposit", "withdrawal", "interest", "fee"):
            self.ticker = None
        return self


class ImportRequest(Strict):
    file_name: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=5_000_000)
    columns: dict[str, str] | None = None

    @field_validator("file_name")
    @classmethod
    def only_the_name(cls, value: str) -> str:
        return re.sub(r"[^\w .()-]", "_", re.split(r"[/\\]", value)[-1])[:120] or "file"


class OwnPrice(Strict):
    day: date
    price: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)]

    _day = field_validator("day")(_past_day)


class StressRequest(Strict):
    """How far each thing falls. Without a choice, the largest sector and company are used."""

    market: Fall = 0.2
    sector: str | None = Field(default=None, max_length=60)
    sector_fall: Fall = 0.3
    security: int | None = None
    company_fall: Fall = 0.5


def _known_shape(value: str) -> str:
    if (ticker := tidy_ticker(value)) is None:
        raise ValueError("That does not look like a ticker.")
    return ticker


class OpenRequest(Strict):
    """Without a ticker, everything in the portfolio that may be a fund."""

    ticker: str | None = Field(default=None, max_length=12)

    @field_validator("ticker")
    @classmethod
    def shape(cls, value: str | None) -> str | None:
        return _known_shape(value) if value else None


class TryRequest(Strict):
    ticker: str = Field(min_length=1, max_length=12)
    amount: Annotated[float, Field(gt=0, le=1e12)]
    new_money: bool = True

    _ticker = field_validator("ticker")(_known_shape)


def routes(config: Config) -> APIRouter:
    router = APIRouter(prefix="/api/portfolios")

    def need(conn, portfolio_id: int) -> dict:
        if (found := store.get(conn, portfolio_id)) is None:
            raise HTTPException(404, GONE)
        return found

    @router.get("")
    def list_portfolios() -> list[dict]:
        with db.session(config.db_path) as conn:
            return store.list_all(conn)

    @router.post("", status_code=201)
    def add_portfolio(wanted: NewPortfolio) -> dict:
        with db.session(config.db_path) as conn:
            new = conn.execute(
                "INSERT INTO portfolios (name, kind, tracks_cash) VALUES (?, ?, ?)",
                (wanted.name, wanted.kind, wanted.tracks_cash),
            ).lastrowid
            return store.get(conn, new)

    @router.get("/{portfolio_id}")
    def see(portfolio_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return view(conn, portfolio_id)

    # The next three only calculate. Nothing is saved, and nothing leaves this Mac.
    @router.get("/{portfolio_id}/risk")
    def see_risk(portfolio_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return risk_view(conn, portfolio_id)

    @router.post("/{portfolio_id}/stress")
    def see_stress(portfolio_id: int, asked: StressRequest) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return stress_view(conn, portfolio_id, **asked.model_dump())

    @router.get("/{portfolio_id}/ratings")
    def see_ratings(portfolio_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return ratings(conn, portfolio_id)

    @router.get("/{portfolio_id}/overlap")
    def see_overlap(portfolio_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return overlap_view(conn, portfolio_id)

    @router.post("/{portfolio_id}/overlap/try")
    def see_try(portfolio_id: int, asked: TryRequest) -> dict:
        """Only calculates: nothing is bought and nothing is saved."""
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            return try_adding(conn, portfolio_id, asked.ticker, asked.amount, asked.new_money)

    # Only when asked, because these two tell the SEC which funds and companies interest you.
    @router.post("/{portfolio_id}/overlap/funds")
    def open_funds(portfolio_id: int, asked: OpenRequest) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            wanted = [asked.ticker] if asked.ticker else to_open(conn, portfolio_id)
        problems = funds.open_many(config, wanted)
        with db.session(config.db_path) as conn:
            return {"problems": problems, "view": overlap_view(conn, portfolio_id)}

    @router.post("/{portfolio_id}/overlap/industries")
    def find_industries(portfolio_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            wanted = to_look_up(conn, portfolio_id)
        done = funds.load_industries(config, wanted) if wanted else 0
        with db.session(config.db_path) as conn:
            return {"done": done, "view": overlap_view(conn, portfolio_id)}

    @router.put("/{portfolio_id}")
    def change(portfolio_id: int, wanted: PortfolioChange) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            if wanted.name is not None:
                conn.execute("UPDATE portfolios SET name = ? WHERE id = ?",
                             (wanted.name, portfolio_id))  # fmt: skip
            if wanted.tracks_cash is not None:
                conn.execute("UPDATE portfolios SET tracks_cash = ? WHERE id = ?",
                             (wanted.tracks_cash, portfolio_id))  # fmt: skip
            if wanted.archived is not None:
                conn.execute(
                    "UPDATE portfolios SET archived_at = CASE WHEN ? THEN "
                    "strftime('%Y-%m-%dT%H:%M:%fZ', 'now') END WHERE id = ?",
                    (wanted.archived, portfolio_id),
                )
            return store.get(conn, portfolio_id)

    @router.delete("/{portfolio_id}")
    def remove(portfolio_id: int) -> list[dict]:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            store.delete(conn, portfolio_id)
            return store.list_all(conn)

    @router.post("/{portfolio_id}/entries", status_code=201)
    def add_entry(portfolio_id: int, wanted: EntryRequest) -> dict:
        return save(portfolio_id, wanted, None)

    @router.put("/{portfolio_id}/entries/{entry_id}")
    def change_entry(portfolio_id: int, entry_id: int, wanted: EntryRequest) -> dict:
        return save(portfolio_id, wanted, entry_id)

    def save(portfolio_id: int, wanted: EntryRequest, entry_id: int | None) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            values = {**wanted.model_dump(), "day": wanted.day.isoformat()}
            store.save_entry(conn, portfolio_id, values, entry_id)
            return view(conn, portfolio_id)

    @router.delete("/{portfolio_id}/entries/{entry_id}")
    def remove_entry(portfolio_id: int, entry_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            store.delete_entry(conn, portfolio_id, entry_id)
            return view(conn, portfolio_id)

    @router.post("/{portfolio_id}/imports/preview")
    def preview_import(portfolio_id: int, given: ImportRequest) -> dict:
        """Does the real thing, then takes it back, so the preview cannot differ from it."""
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            result = store.import_rows(
                conn, portfolio_id, given.file_name, given.text, given.columns
            )
            conn.rollback()
            return result

    @router.post("/{portfolio_id}/imports", status_code=201)
    def import_file(portfolio_id: int, given: ImportRequest) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            result = store.import_rows(
                conn, portfolio_id, given.file_name, given.text, given.columns
            )
            if result["problem"]:
                raise PortfolioError(result["problem"])
            return view(conn, portfolio_id)

    @router.delete("/{portfolio_id}/imports/{import_id}")
    def undo_import(portfolio_id: int, import_id: int) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            store.undo_import(conn, portfolio_id, import_id)
            return view(conn, portfolio_id)

    @router.post("/{portfolio_id}/prices")
    def get_prices(portfolio_id: int) -> dict:
        """Only when asked, because it tells Alpaca which tickers interest you. Never how many."""
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            wanted = {r["security_id"]: r["ticker"] for r in store.rows(conn, portfolio_id)
                      if r["kind"] == "buy"}  # fmt: skip
        loaded, problems = alpaca.load_many(config, wanted)
        with db.session(config.db_path) as conn:
            return {"loaded": loaded, "problems": problems, "view": view(conn, portfolio_id)}

    @router.put("/{portfolio_id}/own-prices/{security_id}")
    def save_own_price(portfolio_id: int, security_id: int, wanted: OwnPrice) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            if security_id not in {r["security_id"] for r in store.rows(conn, portfolio_id)}:
                raise HTTPException(404, "That holding is not in this portfolio.")
            conn.execute(
                "INSERT OR REPLACE INTO own_prices (security_id, day, price) VALUES (?, ?, ?)",
                (security_id, wanted.day.isoformat(), format(wanted.price, "f")),
            )
            return view(conn, portfolio_id)

    @router.delete("/{portfolio_id}/own-prices/{security_id}/{day}")
    def delete_own_price(portfolio_id: int, security_id: int, day: date) -> dict:
        with db.session(config.db_path) as conn:
            need(conn, portfolio_id)
            conn.execute("DELETE FROM own_prices WHERE security_id = ? AND day = ?",
                         (security_id, day.isoformat()))  # fmt: skip
            return view(conn, portfolio_id)

    return router
