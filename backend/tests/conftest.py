from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.config import Config
from app.main import create_app

ORIGIN = "http://127.0.0.1:8765"


@pytest.fixture
def config(tmp_path: Path) -> Config:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>Almanac</title>")
    (dist / "app.js").write_text("1")
    # A zero free-space floor keeps tests independent of how full this Mac is.
    return Config(tmp_path, tmp_path / "data", dist, min_free_bytes=0)


@pytest.fixture
def conn(config):
    db.migrate(config)
    with db.session(config.db_path) as connection:
        yield connection


@pytest.fixture
def client(config):
    with TestClient(create_app(config), base_url=ORIGIN, headers={"Origin": ORIGIN}) as c:
        yield c
