import ast
from pathlib import Path

import pytest

import app
from app import db


def test_status_reports_health_and_source_registry(client):
    body = client.get("/api/status").json()
    assert body["schema_version"] == len(db.available_migrations())
    assert body["backup_count"] == 1
    assert {s["status"] for s in body["sources"]} == {"planned"}
    assert all(s["last_success_at"] is None for s in body["sources"])


def test_settings_round_trip_and_partial_update(client):
    assert client.get("/api/settings").json() == {
        "display_name": "", "sec_contact_email": "", "cash_rate": "",
    }  # fmt: skip
    client.put("/api/settings", json={"display_name": " Sam ", "sec_contact_email": "a@b.co"})
    result = client.put("/api/settings", json={"display_name": "Alex"}).json()
    assert result == {"display_name": "Alex", "sec_contact_email": "a@b.co", "cash_rate": ""}
    assert (
        client.put("/api/settings", json={"sec_contact_email": ""}).json()["sec_contact_email"]
        == ""
    )


@pytest.mark.parametrize(
    "body",
    [
        {"sec_contact_email": "nope"},
        {"sec_contact_email": "a@b.co\r\nX-Evil: 1"},
        {"display_name": "x" * 41},
        {"display_name": "a\u202eb"},
        {"surprise": "x"},
        {"cash_rate": "-1"},
        {"cash_rate": "26"},
        {"cash_rate": "nan"},
        {"cash_rate": "4.2%"},
    ],
)
def test_bad_settings_are_rejected(client, body):
    assert client.put("/api/settings", json=body).status_code == 422


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:9999"])
def test_other_websites_cannot_change_anything(client, origin):
    response = client.put("/api/settings", json={"display_name": "x"}, headers={"Origin": origin})
    assert response.status_code == 403
    assert client.get("/api/settings").json()["display_name"] == ""


def test_missing_origin_is_blocked(client):
    del client.headers["origin"]
    assert client.post("/api/backups").status_code == 403


def test_rebinding_attack_is_blocked(client):
    assert client.get("/api/settings", headers={"Host": "evil.example"}).status_code == 400


def test_security_headers(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/health").headers["cache-control"] == "no-store"


def test_interface_routing(client):
    assert "Almanac" in client.get("/portfolio").text
    assert client.get("/app.js").text == "1"
    assert client.get("/missing.js").status_code == 404
    assert client.get("/api/unknown").status_code == 404


def test_files_outside_the_interface_are_unreachable(client, config):
    (config.project_root / "secret.txt").write_text("secret")
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/%2Fetc%2Fpasswd"):
        assert "secret" not in client.get(path).text and "root:" not in client.get(path).text


def test_damaged_database_gives_a_clear_message(client, config):
    config.db_path.write_bytes(b"garbage" * 1000)
    for side in ("-wal", "-shm"):
        Path(f"{config.db_path}{side}").unlink(missing_ok=True)
    response = client.get("/api/settings")
    assert response.status_code == 503 and "backups" in response.json()["detail"]


def test_unfinished_jobs_are_marked_interrupted_on_start(config):
    from fastapi.testclient import TestClient

    from app.main import create_app

    db.migrate(config)
    with db.session(config.db_path) as conn:
        conn.execute("INSERT INTO job_runs (job, started_at) VALUES ('x', '2026-01-01')")
    with TestClient(create_app(config)), db.session(config.db_path) as conn:
        assert conn.execute("SELECT outcome FROM job_runs").fetchone()[0] == "interrupted"


def test_no_order_execution_code():
    """No function, route or import may exist for trading or moving money."""
    banned = (
        "place_order",
        "submit_order",
        "create_order",
        "cancel_order",
        "withdraw_funds",
        "transfer_funds",
        "exercise_option",
        "tradingclient",
        "paper-api.",
        "//api.alpaca",
    )
    for file in Path(app.__file__).parent.rglob("*.py"):
        source = file.read_text().lower()
        ast.parse(source)
        assert not [word for word in banned if word in source], file
