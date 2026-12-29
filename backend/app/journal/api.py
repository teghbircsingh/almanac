"""Routes for theses and the journal. They can add, and never change or remove."""

import unicodedata
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from .. import db, keychain, storage
from ..config import Config
from ..ingest import alpaca
from ..portfolio.imports import tidy_ticker
from . import decisions, diary, lessons, measures, thesis

GONE = "That does not exist."


def _words(value: str) -> str:
    """Ordinary text with line breaks. Hidden control characters are refused."""
    value = value.replace("\r\n", "\n").replace("\t", " ").strip()
    if any(unicodedata.category(c) == "Cc" and c != "\n" for c in value):
        raise ValueError("Use ordinary characters only.")
    return value


def _link(value: str | None) -> str | None:
    if not value:
        return None
    if not value.startswith(("https://", "http://")) or any(c in value for c in " \n<>\"'\\"):
        raise ValueError("A link must start with https:// and hold no spaces.")
    return value


def _day(value: date) -> date:
    if value > date.today():
        raise ValueError("The date is in the future.")
    if value.year < 1950:
        raise ValueError("Check the year.")
    return value


def _shape(value: str | None) -> str | None:
    if not value:
        return None
    if (ticker := tidy_ticker(value)) is None:
        raise ValueError("That does not look like a ticker.")
    return ticker


Line = Annotated[str, Field(max_length=500), AfterValidator(_words), Field(min_length=1)]
Long = Annotated[str, Field(max_length=4000), AfterValidator(_words)]
Url = Annotated[str | None, Field(max_length=500), AfterValidator(_link)]
Lines = Annotated[list[Line], Field(max_length=20)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Point(Strict):
    text: Line
    url: Url = None
    origin: Literal["you", "almanac"] = "you"


class AssumptionRequest(Strict):
    statement: Line
    breaks: bool = False
    measure: str | None = None
    test: Literal["at_least", "at_most", "rises", "falls"] | None = None
    level: float | None = Field(default=None, ge=-1e15, le=1e15)
    every: Literal["annual", "quarterly"] | None = None

    @model_validator(mode="after")
    def complete(self) -> "AssumptionRequest":
        if not self.measure:
            self.measure = self.test = self.level = self.every = None
            return self
        if self.measure not in measures.UNITS:
            raise ValueError("Almanac cannot test that figure.")
        if not self.test or not self.every:
            raise ValueError("Choose what should happen to the figure, and how often to check.")
        if self.every == "quarterly" and self.measure in measures.ONLY_YEARLY:
            raise ValueError("That figure only makes sense for a full year.")
        if self.test in ("rises", "falls"):
            self.level = None
        elif self.level is None:
            raise ValueError("Enter the level to compare with.")
        return self


class ThesisRequest(Strict):
    summary: Long
    stage: Literal["researching", "owned", "passed", "closed"] = "researching"
    horizon: Literal["under_1", "1_to_3", "3_to_5", "over_5"] | None = None
    evidence_for: list[Point] = Field(default=[], max_length=20)
    evidence_against: list[Point] = Field(default=[], max_length=20)
    wrong_if: Lines
    expected: Lines = []
    catalysts: Lines = []
    questions: Lines = []
    valuation: int | Literal["keep"] | None = None
    change_note: Long | None = None

    @model_validator(mode="after")
    def complete(self) -> "ThesisRequest":
        if not self.summary:
            raise ValueError("Write the idea first.")
        if not self.wrong_if:
            raise ValueError("Write at least one thing that would prove you wrong.")
        return self

    def values(self) -> dict:
        def side(points: list[Point]) -> list[dict]:
            return [{"text": p.text, "url": p.url, "from": p.origin} for p in points]

        kept = self.model_dump(exclude={"evidence_for", "evidence_against"})
        return {**kept, "for": side(self.evidence_for), "against": side(self.evidence_against)}


class NewThesis(ThesisRequest):
    company_id: int
    assumptions: list[AssumptionRequest] = Field(default=[], max_length=20)


class ReviewRequest(Strict):
    status: Literal["supported", "partly", "contradicted", "too_early", "unknown", "dropped"]
    note: Long
    url: Url = None

    @model_validator(mode="after")
    def reason(self) -> "ReviewRequest":
        if not self.note:
            raise ValueError("Say why, in a few words.")
        return self


class EntryRequest(Strict):
    kind: Literal["bought", "sold", "passed", "note"]
    day: Annotated[date, AfterValidator(_day)]
    ticker: Annotated[str | None, Field(max_length=12), AfterValidator(_shape)] = None
    thesis_id: int | None = None
    amount: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)] | None = None
    why: Long
    expected: Long | None = None
    unsure: Long | None = None
    drew: Long | None = None
    catalysts: Long | None = None
    evidence: Long | None = None
    feeling: Long | None = None
    change_mind: Long | None = None
    horizon: Long | None = None
    hold_months: int | None = Field(default=None, ge=1, le=600)

    @model_validator(mode="after")
    def complete(self) -> "EntryRequest":
        if not self.why:
            raise ValueError("Write why. That is the part you will want to read later.")
        if self.kind != "note" and not self.ticker:
            raise ValueError("Enter a ticker.")
        if self.kind == "note":
            self.amount = self.hold_months = None
        return self


class Addition(Strict):
    text: Long
    mistake: bool = False

    @model_validator(mode="after")
    def some(self) -> "Addition":
        if not self.text:
            raise ValueError("Write something first.")
        return self


class DecisionReview(Strict):
    quality: Literal["reasonable", "mixed", "weak", "unsure"]
    luck: Literal["luck", "both", "reasons", "unsure"]
    why: Long
    reasoning: Long | None = None
    ignored: Long | None = None
    drivers: Long | None = None
    missed: Long | None = None
    company: Long | None = None
    case: Long | None = None
    again: Long | None = None

    @model_validator(mode="after")
    def reason(self) -> "DecisionReview":
        if not self.why:
            raise ValueError("Say why you judge the decision this way.")
        return self


class Lesson(Strict):
    topic: Literal["reasoning", "information", "valuation", "patience", "feelings", "luck", "other"]
    text: Long
    next_time: Long | None = None
    entry_id: int | None = None

    @model_validator(mode="after")
    def some(self) -> "Lesson":
        if not self.text:
            raise ValueError("Write the lesson first.")
        self.next_time = self.next_time or None
        return self


class LessonNote(Strict):
    text: Line
    retired: bool = False


def routes(config: Config, changed: Callable[[], object]) -> APIRouter:
    """`changed` runs after each save, so the notes can follow."""
    router = APIRouter(prefix="/api")

    @router.get("/theses")
    def list_theses(company_id: int | None = None) -> list[dict]:
        with db.session(config.db_path) as conn:
            return thesis.listing(conn, company_id)

    @router.get("/theses/choices/{company_id}")
    def see_choices(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            return thesis.choices(conn, company_id)

    @router.get("/theses/{thesis_id}")
    def see(thesis_id: int) -> dict:
        return act(lambda conn: None, thesis_id)

    @router.post("/theses", status_code=201)
    def add_thesis(wanted: NewThesis) -> dict:
        values = {**wanted.values(), "change_note": None}
        if values["valuation"] == "keep":
            values["valuation"] = None
        with db.session(config.db_path) as conn:
            made = thesis.create(conn, wanted.company_id, values)
            result = thesis.view(conn, made)
        changed()
        return result

    @router.post("/theses/{thesis_id}/versions", status_code=201)
    def add_version(thesis_id: int, wanted: ThesisRequest) -> dict:
        return act(lambda conn: thesis.update(conn, thesis_id, wanted.values()), thesis_id, True)

    @router.post("/theses/{thesis_id}/assumptions", status_code=201)
    def add_assumption(thesis_id: int, wanted: AssumptionRequest) -> dict:
        return act(lambda conn: thesis.assume(conn, thesis_id, wanted.model_dump()), thesis_id,
                   True)  # fmt: skip

    @router.post("/theses/{thesis_id}/assumptions/{assumption_id}/reviews", status_code=201)
    def add_review(thesis_id: int, assumption_id: int, wanted: ReviewRequest) -> dict:
        return act(lambda conn: thesis.review(conn, thesis_id, assumption_id,
                                              wanted.model_dump()), thesis_id, True)  # fmt: skip

    def act(run: Callable, thesis_id: int, saved: bool = False) -> dict:
        try:
            with db.session(config.db_path) as conn:
                run(conn)
                result = thesis.view(conn, thesis_id)
        except thesis.Missing:
            raise HTTPException(404, GONE) from None
        if saved:
            changed()
        return result

    @router.get("/journal")
    def list_entries() -> list[dict]:
        with db.session(config.db_path) as conn:
            return diary.entries(conn)

    @router.post("/journal", status_code=201)
    def add_entry(wanted: EntryRequest) -> list[dict]:
        amount = None if wanted.amount is None else format(wanted.amount, "f")
        values = {**wanted.model_dump(), "day": wanted.day.isoformat(), "amount": amount}
        with db.session(config.db_path) as conn:
            diary.add(conn, values)
            result = diary.entries(conn)
        changed()
        return result

    @router.post("/journal/{entry_id}/additions", status_code=201)
    def add_later(entry_id: int, wanted: Addition) -> list[dict]:
        with db.session(config.db_path) as conn:
            if not diary.add_later(conn, entry_id, wanted.text, wanted.mistake):
                raise HTTPException(404, GONE)
            result = diary.entries(conn)
        changed()
        return result

    @router.get("/decisions")
    def list_decisions() -> list[dict]:
        with db.session(config.db_path) as conn:
            return decisions.listing(conn)

    @router.get("/decisions/{entry_id}")
    def see_decision(entry_id: int) -> dict:
        try:
            with db.session(config.db_path) as conn:
                return decisions.view(conn, entry_id)
        except decisions.Missing:
            raise HTTPException(404, GONE) from None

    @router.post("/decisions/{entry_id}/reviews", status_code=201)
    def add_look_back(entry_id: int, wanted: DecisionReview) -> dict:
        try:
            with db.session(config.db_path) as conn:
                decisions.review(conn, entry_id, wanted.model_dump())
                result = decisions.view(conn, entry_id)
        except decisions.Missing:
            raise HTTPException(404, GONE) from None
        changed()
        return result

    @router.post("/decisions/prices")
    def get_prices() -> dict:
        """Only when asked, because it tells Alpaca which tickers interest you."""
        with db.session(config.db_path) as conn:
            wanted, unknown = decisions.shares(conn)
        loaded, problems = alpaca.load_many(config, wanted)
        if not any(p.startswith("Stopped") for p in problems):
            try:
                alpaca.load_market(config)
            except (alpaca.SourceError, storage.StorageLimitError,
                    keychain.KeychainError) as error:  # fmt: skip
                problems.append(f"{alpaca.MARKET_FUND[0]}: {error}")
        problems += [f"{t}: download this company first, under Companies." for t in unknown]
        changed()
        return {"loaded": loaded, "problems": problems}

    @router.get("/lessons")
    def list_lessons() -> list[dict]:
        with db.session(config.db_path) as conn:
            return lessons.listing(conn)

    @router.post("/lessons", status_code=201)
    def add_lesson(wanted: Lesson) -> list[dict]:
        with db.session(config.db_path) as conn:
            lessons.add(conn, wanted.model_dump())
            result = lessons.listing(conn)
        changed()
        return result

    @router.post("/lessons/{lesson_id}/notes", status_code=201)
    def add_lesson_note(lesson_id: int, wanted: LessonNote) -> list[dict]:
        with db.session(config.db_path) as conn:
            if not lessons.note(conn, lesson_id, wanted.text, wanted.retired):
                raise HTTPException(404, GONE)
            result = lessons.listing(conn)
        changed()
        return result

    return router
