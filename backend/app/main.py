"""The local web server: JSON under /api, the interface everywhere else."""

import re
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__, db, storage
from .config import Config, load_config
from .logs import setup_logging
from .market_hours import market_status

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}
DEFAULT_SETTINGS = {"display_name": "", "sec_contact_email": ""}


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: str | None = Field(default=None, max_length=40)
    sec_contact_email: str | None = Field(default=None, max_length=254)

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
            conn.execute(
                "UPDATE job_runs SET outcome = 'interrupted', finished_at = ? "
                "WHERE finished_at IS NULL",
                (datetime.now(UTC).isoformat(),),
            )
        db.backup_if_due(config)
        logger.info("Almanac %s started", __version__)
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
