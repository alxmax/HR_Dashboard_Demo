# tested-by: API-TIME-OFF-011, DB-TIME-OFF-STORE-012, ARCH-API-001
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api import _time_off  # noqa: E402
from api.index import app  # noqa: E402
from db.migrate import migrate  # noqa: E402

client = TestClient(app)
VALID = {"emp_id": "E008", "leave_type": "Vacation", "date_from": "2026-12-21", "date_to": "2026-12-23", "note": "Family event"}
TEST_DB = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")


@pytest.mark.parametrize(
    "change",
    [
        {"emp_id": "E999"},
        {"leave_type": "Sabbatical"},
        {"date_from": "2026-12-23", "date_to": "2026-12-21"},
        {"date_from": "2026-01-01", "date_to": "2026-03-15"},
        {"note": "x" * 281},
        {"note": "<script>alert(1)</script>"},
        {"date_from": "not-a-date"},
        {"extra": "field"},
    ],
    ids=["unknown-emp", "bad-type", "reversed-dates", "span-too-long", "note-too-long", "markup", "bad-date", "extra-field"],
)
def test_rejects_invalid_input(change, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert client.post("/api/time-off", json=VALID | change).status_code == 422


def test_rejects_missing_field():
    body = dict(VALID)
    body.pop("leave_type")
    assert client.post("/api/time-off", json=body).status_code == 422


def test_without_database_returns_503(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert client.post("/api/time-off", json=VALID).status_code == 503


@pytest.fixture
def db(monkeypatch):
    import psycopg

    with psycopg.connect(TEST_DB) as conn:
        conn.execute("DROP TABLE IF EXISTS time_off_requests")
    _time_off._migrated_urls.clear()
    monkeypatch.setenv("DATABASE_URL", TEST_DB)
    monkeypatch.setenv("CRON_SECRET", "test-secret")
    return TEST_DB


def _post(ip: str, body: dict = VALID):
    return client.post("/api/time-off", json=body, headers={"x-forwarded-for": ip})


@needs_db
def test_schema_created_on_first_request(db):
    assert client.get("/api/time-off").json() == []
    assert migrate(db) == ["001_time_off_requests.sql"]  # idempotent re-run


@needs_db
def test_create_and_list(db):
    r = _post("10.0.0.1")
    assert r.status_code == 201
    row = r.json()
    assert {k: row[k] for k in VALID} == VALID
    assert "client_hash" not in row
    listed = client.get("/api/time-off").json()
    assert [x["id"] for x in listed] == [row["id"]]
    assert "client_hash" not in listed[0]


@needs_db
def test_rate_limit_per_client(db):
    for _ in range(_time_off.RATE_LIMIT):
        assert _post("10.0.0.2").status_code == 201
    assert _post("10.0.0.2").status_code == 429
    assert _post("10.0.0.3").status_code == 201


@needs_db
def test_row_cap(db):
    import psycopg

    client.get("/api/time-off")  # first request creates the table
    with psycopg.connect(db) as conn:
        conn.execute(
            "INSERT INTO time_off_requests (emp_id, leave_type, date_from, date_to, client_hash)"
            " SELECT 'E001', 'Vacation', '2026-12-01', '2026-12-02', 'seed-' || g FROM generate_series(1, %s) g",
            (_time_off.ROW_CAP,),
        )
    assert _post("10.0.0.4").status_code == 409


@needs_db
def test_cron_reset_requires_secret(db):
    _post("10.0.0.5")
    assert client.get("/api/cron/reset-time-off").status_code == 401
    assert client.get("/api/cron/reset-time-off", headers={"authorization": "Bearer wrong"}).status_code == 401
    r = client.get("/api/cron/reset-time-off", headers={"authorization": "Bearer test-secret"})
    assert r.status_code == 200 and r.json() == {"deleted": 1}
    assert client.get("/api/time-off").json() == []


@needs_db
def test_database_rejects_reversed_dates(db):
    import psycopg

    client.get("/api/time-off")  # first request creates the table
    with pytest.raises(psycopg.errors.CheckViolation):
        with psycopg.connect(db) as conn:
            conn.execute(
                "INSERT INTO time_off_requests (emp_id, leave_type, date_from, date_to, client_hash)"
                " VALUES ('E001', 'Vacation', '2026-12-10', '2026-12-01', 'x')"
            )


def test_migrate_cli_requires_database_url():
    import subprocess

    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    r = subprocess.run([sys.executable, str(ROOT / "db" / "migrate.py")], env=env, capture_output=True, text=True)
    assert r.returncode != 0 and "DATABASE_URL" in r.stderr
