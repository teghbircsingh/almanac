"""The local web server: JSON under /api, the interface everywhere else."""

import re
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import (
    __version__,
    companies,
    compare,
    connections,
    db,
    keychain,
    money_flow,
    outlook,
    research,
    storage,
)
from .config import Config, load_config
from .drivers import DriverRequest, drivers
from .explain import ENTRIES
from .fundamentals.statements import statements
from .ingest import alpaca, sec
from .ingest.client import NoDataError, SourceError
from .journal import api as journal_api
from .journal.diary import JournalError
from .logs import setup_logging
from .market_hours import market_status
from .metric_warnings import metric_warnings
from .portfolio import api as portfolio_api
from .portfolio.imports import ImportProblem
from .portfolio.store import PortfolioError
from .valuation import saved
from .valuation.company import CalculatorInput, Changes, calculate, value_company
from .valuation.engine import AssumptionError
from .valuation.multiples import multiples
from .vault import api as vault_api

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}
NOT_LOADED = "That company has not been loaded."
DEFAULT_SETTINGS = {"display_name": "", "sec_contact_email": "", "cash_rate": ""}


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: str | None = Field(default=None, max_length=40)
    sec_contact_email: str | None = Field(default=None, max_length=254)
    # Percent a year on safe cash, for the Sharpe and Sortino ratios. Empty means not given.
    cash_rate: str | None = Field(default=None, max_length=6)

    @field_validator("cash_rate")
    @classmethod
    def a_rate(cls, value: str | None) -> str | None:
        shape = r"\d{1,2}(\.\d{1,3})?"
        if value and (not re.fullmatch(shape, value, re.ASCII) or float(value) > 25):
            raise ValueError("Enter a yearly rate from 0 to 25 percent, such as 4.2.")
        return value

    @field_validator("display_name")
    @classmethod
    def printable(cls, value: str | None) -> str | None:
        if value and not value.isprintable():
            raise ValueError("Use ordinary characters only.")
        return value

    @field_validator("sec_contact_email")
    @classmethod
    def looks_like_email(cls, value: str | None) -> str | None:
        # This is later sent as a web header, so line breaks and spaces must never pass.
        if value and not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", value, re.ASCII):
            raise ValueError("Enter a valid email address, or leave it empty.")
        return value


class AlpacaKeys(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True)

    key_id: SecretStr = Field(max_length=200)
    secret: SecretStr = Field(max_length=200)


class CompanyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    ticker: str = Field(min_length=1, max_length=10)


COMPANIES = """
SELECT companies.id, companies.name, industry, cik, facts_updated_at,
    (SELECT ticker FROM ticker_history JOIN securities ON securities.id = security_id
     WHERE company_id = companies.id AND valid_to IS NULL ORDER BY security_id LIMIT 1) AS ticker,
    (SELECT max(day) FROM prices_daily JOIN securities ON securities.id = security_id
     WHERE company_id = companies.id) AS last_price_on,
    (SELECT count(*) FROM facts WHERE company_id = companies.id) AS fact_count
FROM companies
"""


def read_settings(conn: sqlite3.Connection) -> dict[str, str]:
    saved = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM settings")}
    return {key: saved.get(key, default) for key, default in DEFAULT_SETTINGS.items()}


def create_app(config: Config | None = None) -> FastAPI:
    config = config or load_config()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger = setup_logging(config)
        db.migrate(config)
        with db.session(config.db_path) as conn:
            connections.sync(conn)
            conn.execute(
                "UPDATE job_runs SET outcome = 'interrupted', finished_at = ? "
                "WHERE finished_at IS NULL",
                (datetime.now(UTC).isoformat(),),
            )
        db.backup_if_due(config)
        logger.info("Almanac %s started", __version__)
        vault_api.sync_soon(config)
        yield
        logger.info("Almanac stopped")

    app = FastAPI(
        title="Almanac", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None
    )

    @app.middleware("http")
    async def protect(request: Request, call_next):
        # Another website open in the browser must not be able to change anything here.
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            if origin != f"http://{request.headers.get('host')}":
                return JSONResponse({"detail": "Request blocked: unknown origin."}, 403)
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # Added last so it runs first: rejects names other than this Mac's own address.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"], www_redirect=False
    )

    @app.exception_handler(sqlite3.Error)
    async def database_problem(_: Request, error: sqlite3.Error) -> JSONResponse:
        setup_logging(config).error("Database error: %s", error)
        return JSONResponse(
            {"detail": "Almanac could not read its database. Your backups are not affected."}, 503
        )

    @app.exception_handler(SourceError)
    async def source_problem(_: Request, error: SourceError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 404 if isinstance(error, NoDataError) else 502)

    @app.exception_handler(AssumptionError)
    async def assumption_problem(_: Request, error: AssumptionError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 422)

    @app.exception_handler(storage.StorageLimitError)
    async def storage_problem(_: Request, error: storage.StorageLimitError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 507)

    @app.exception_handler(vault_api.VaultError)
    async def vault_problem(_: Request, error: vault_api.VaultError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(PortfolioError)
    async def portfolio_problem(_: Request, error: PortfolioError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(JournalError)
    async def journal_problem(_: Request, error: JournalError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(ImportProblem)
    async def import_problem(_: Request, error: ImportProblem) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 422)

    @app.exception_handler(keychain.KeychainError)
    async def keychain_problem(_: Request, error: keychain.KeychainError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 400)

    @app.get("/api/health")
    def health() -> dict:
        return {"app": "almanac", "version": __version__}

    @app.get("/api/market")
    def market() -> dict:
        return market_status(datetime.now(UTC))

    @app.get("/api/status")
    def status() -> dict:
        with db.session(config.db_path) as conn:
            version = db.schema_version(conn)
            sources = [dict(row) for row in conn.execute("SELECT * FROM sources ORDER BY name")]
        backups = db.list_backups(config)
        return {
            "version": __version__,
            "schema_version": version,
            "storage": storage.report(config).as_dict(),
            "last_backup_at": (
                datetime.fromtimestamp(backups[0].stat().st_mtime, UTC).isoformat()
                if backups
                else None
            ),
            "backup_count": len(backups),
            "sources": sources,
        }

    @app.get("/api/settings")
    def get_settings() -> dict[str, str]:
        with db.session(config.db_path) as conn:
            return read_settings(conn)

    @app.put("/api/settings")
    def put_settings(update: SettingsUpdate) -> dict[str, str]:
        with db.session(config.db_path) as conn:
            for key, value in update.model_dump(exclude_none=True).items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE "
                    "SET value = excluded.value, "
                    "updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')",
                    (key, value),
                )
            return read_settings(conn)

    # Keys go in, but no route ever sends one back.
    @app.get("/api/keys/alpaca")
    def alpaca_keys() -> dict:
        return {"saved": alpaca.has_keys()}

    @app.put("/api/keys/alpaca")
    def save_alpaca_keys(keys: AlpacaKeys) -> dict:
        previous = {name: keychain.read(name) for name in (alpaca.KEY_ID, alpaca.SECRET)}
        try:
            keychain.save(alpaca.KEY_ID, keys.key_id.get_secret_value())
            keychain.save(alpaca.SECRET, keys.secret.get_secret_value())
            alpaca.check_keys(config)
        except Exception:
            # Keep whatever worked before, rather than a pair that was refused.
            for name, value in previous.items():
                keychain.save(name, value) if value else keychain.delete(name)
            raise
        return {"saved": True}

    @app.delete("/api/keys/alpaca")
    def delete_alpaca_keys() -> dict:
        keychain.delete(alpaca.KEY_ID)
        keychain.delete(alpaca.SECRET)
        with db.session(config.db_path) as conn:
            conn.execute("UPDATE sources SET status = 'planned' WHERE id = 'alpaca'")
        return {"saved": False}

    @app.get("/api/explain")
    def explain() -> list[dict]:
        return [asdict(entry) for entry in ENTRIES]

    @app.get("/api/search")
    def search(q: str = Query(default="", max_length=80)) -> dict:
        """Reads the saved list only. Filling it is a separate, deliberate request."""
        with db.session(config.db_path) as conn:
            count = conn.execute("SELECT count(*) FROM sec_listings").fetchone()[0]
            return {
                "listed": count,
                "has_email": bool(read_settings(conn)["sec_contact_email"]),
                "results": companies.search(conn, q),
            }

    @app.post("/api/listings")
    def refresh_listings() -> dict:
        sec.refresh_listings(config)
        with db.session(config.db_path) as conn:
            return {"listed": conn.execute("SELECT count(*) FROM sec_listings").fetchone()[0]}

    @app.get("/api/companies")
    def list_companies() -> list[dict]:
        with db.session(config.db_path) as conn:
            return [dict(row) for row in conn.execute(f"{COMPANIES} ORDER BY companies.name")]

    @app.post("/api/companies")
    def load_company(wanted: CompanyRequest) -> dict:
        """Financials first. A price problem is reported, but does not undo them."""
        company_id = sec.load_company(config, wanted.ticker)
        price_problem = None
        try:
            alpaca.load_prices(config, company_id)
        except (SourceError, storage.StorageLimitError, keychain.KeychainError) as error:
            price_problem = str(error)
        with db.session(config.db_path) as conn:
            row = conn.execute(f"{COMPANIES} WHERE companies.id = ?", (company_id,)).fetchone()
            outlook.record(conn, company_id)
        vault_api.sync_soon(config)
        return {**dict(row), "price_problem": price_problem}

    @app.get("/api/companies/{company_id}")
    def company_overview(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            if (found := companies.overview(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.get("/api/companies/{company_id}/prices")
    def company_prices(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            if not conn.execute("SELECT 1 FROM companies WHERE id = ?", (company_id,)).fetchone():
                raise HTTPException(404, NOT_LOADED)
            return companies.price_history(conn, company_id)

    @app.get("/api/companies/{company_id}/statements")
    def company_statements(
        company_id: int,
        period: Literal["annual", "quarterly"] = "annual",
        as_of: date | None = None,
    ) -> dict:
        with db.session(config.db_path) as conn:
            if not conn.execute("SELECT 1 FROM companies WHERE id = ?", (company_id,)).fetchone():
                raise HTTPException(404, NOT_LOADED)
            return statements(conn, company_id, period, as_of.isoformat() if as_of else None)

    @app.get("/api/companies/{company_id}/valuations")
    def saved_valuations(company_id: int) -> list[dict]:
        with db.session(config.db_path) as conn:
            return saved.saved(conn, company_id)

    @app.post("/api/companies/{company_id}/valuations", status_code=201)
    def save_valuation(company_id: int, wanted: saved.SaveRequest) -> list[dict]:
        with db.session(config.db_path) as conn:
            if not saved.save(conn, company_id, wanted):
                raise HTTPException(404, NOT_LOADED)
            return saved.saved(conn, company_id)

    @app.delete("/api/companies/{company_id}/valuations/{saved_id}")
    def delete_valuation(company_id: int, saved_id: int) -> list[dict]:
        with db.session(config.db_path) as conn:
            if not saved.delete(conn, company_id, saved_id):
                raise HTTPException(404, "That saved valuation no longer exists.")
            return saved.saved(conn, company_id)

    # Nothing is saved by the routes below: they only calculate.
    @app.post("/api/companies/{company_id}/valuation")
    def company_valuation(company_id: int, changes: Changes) -> dict:
        with db.session(config.db_path) as conn:
            if (found := value_company(conn, company_id, changes)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.post("/api/companies/{company_id}/drivers")
    def company_drivers(company_id: int, asked: DriverRequest) -> dict:
        with db.session(config.db_path) as conn:
            if (found := drivers(conn, company_id, asked)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.get("/api/companies/{company_id}/money-flow")
    def company_money_flow(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            if (found := money_flow.money_flow(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.get("/api/compare/choices")
    def compare_choices() -> list[dict]:
        with db.session(config.db_path) as conn:
            return compare.choices(conn)

    @app.get("/api/compare")
    def compare_two(a: str = Query(max_length=60), b: str = Query(max_length=60)) -> dict:
        with db.session(config.db_path) as conn:
            found = compare.compare(conn, a, b)
            if isinstance(found, str):
                raise HTTPException(404, found)
            return found

    @app.post("/api/market-fund")
    def load_market_fund() -> dict:
        """One fund that follows the whole US market, downloaded only when the user asks."""
        alpaca.load_market(config)
        return {"loaded": True}

    @app.get("/api/companies/{company_id}/multiples")
    def company_multiples(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            if (found := multiples(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.get("/api/companies/{company_id}/summary")
    def company_summary(company_id: int) -> dict:
        with db.session(config.db_path) as conn:
            if (found := research.summary(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    @app.get("/api/companies/{company_id}/outlook")
    def company_outlook(company_id: int) -> dict:
        """Calculated when asked. Ratings are saved only when new data is downloaded."""
        with db.session(config.db_path) as conn:
            if (found := outlook.outlook(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            days = companies.price_history(conn, company_id)["days"]
            past = outlook.past_ratings(conn, company_id, days)
            return {**found, "tested": outlook.TESTED, "past": past}

    @app.get("/api/connections")
    def connection_directory() -> dict:
        with db.session(config.db_path) as conn:
            return connections.directory(conn)

    @app.get("/api/connections/map")
    def connection_map(
        center: str = Query(max_length=60), opened: str = Query(default="", max_length=4000)
    ) -> dict:
        with db.session(config.db_path) as conn:
            found = connections.surroundings(conn, center, [k for k in opened.split(",") if k])
            if found is None:
                raise HTTPException(404, "That company is not on the map.")
            return found

    @app.get("/api/connections/shapes")
    def connection_shapes(center: str = Query(max_length=60)) -> dict:
        with db.session(config.db_path) as conn:
            if (found := connections.shapes(conn, center)) is None:
                raise HTTPException(404, "That company is not on the map.")
            return found

    @app.get("/api/connections/views")
    def connection_views() -> list[dict]:
        with db.session(config.db_path) as conn:
            return connections.list_views(conn)

    @app.post("/api/connections/views", status_code=201)
    def save_connection_view(wanted: connections.ViewRequest) -> list[dict]:
        with db.session(config.db_path) as conn:
            if problem := connections.save_view(conn, wanted):
                raise HTTPException(409, problem)
            return connections.list_views(conn)

    @app.delete("/api/connections/views/{view_id}")
    def delete_connection_view(view_id: int) -> list[dict]:
        with db.session(config.db_path) as conn:
            if not connections.delete_view(conn, view_id):
                raise HTTPException(404, "That view no longer exists.")
            return connections.list_views(conn)

    @app.get("/api/companies/{company_id}/warnings")
    def company_warnings(company_id: int) -> list[dict]:
        with db.session(config.db_path) as conn:
            if (found := metric_warnings(conn, company_id)) is None:
                raise HTTPException(404, NOT_LOADED)
            return found

    app.include_router(vault_api.routes(config))
    app.include_router(portfolio_api.routes(config))
    app.include_router(journal_api.routes(config, lambda: vault_api.sync_soon(config)))

    @app.post("/api/tools/dcf")
    def dcf_calculator(given: CalculatorInput) -> dict:
        return calculate(given)

    @app.post("/api/backups", status_code=201)
    def create_backup() -> dict:
        return {"name": db.backup(config).name}

    @app.get("/{path:path}", include_in_schema=False)
    def interface(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Unknown address.")
        root: Path = config.frontend_dist.resolve()
        wanted = (root / path).resolve()
        if wanted.is_file() and wanted.is_relative_to(root):
            return FileResponse(wanted)
        if Path(path).suffix or not (root / "index.html").is_file():
            raise HTTPException(404, "Not found.")
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})

    return app
