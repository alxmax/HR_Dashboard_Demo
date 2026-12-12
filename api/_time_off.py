# implements: DRAFT-API-TIME-OFF
"""POST/GET /api/time-off: leave requests stored in Postgres (Neon).

This is a public, unauthenticated write endpoint on a demo, so every guard is
explicit and tested:
  - input: emp_id must exist in data/employees.json, leave_type is an enum,
    date_from <= date_to, at most MAX_SPAN_DAYS days, note <= 280 chars with
    no '<' or '>', unknown fields rejected;
  - rate limit: at most RATE_LIMIT requests per client per RATE_WINDOW (429);
  - row cap: at most ROW_CAP rows in the table (409); a daily cron wipes it;
  - the client's IP is stored only as a salted hash.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from psycopg.rows import dict_row

from db.migrate import apply as apply_migrations

ROOT = Path(__file__).resolve().parents[1]
MAX_SPAN_DAYS = 60
RATE_LIMIT = 5
RATE_WINDOW = timedelta(minutes=10)
ROW_CAP = 200
LIST_LIMIT = 50

router = APIRouter()


@lru_cache(maxsize=None)
def known_emp_ids() -> frozenset[str]:
    rows = json.loads((ROOT / "data" / "employees.json").read_text(encoding="utf-8"))
    return frozenset(r["emp_id"] for r in rows)


class TimeOffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    emp_id: str = Field(max_length=8, examples=["E008"])
    leave_type: Literal["Medical", "Vacation", "Training", "Personal"]
    date_from: date = Field(examples=["2026-12-21"])
    date_to: date = Field(examples=["2026-12-23"])
    note: str = Field(default="", max_length=280, examples=["Family event"])

    @field_validator("emp_id")
    @classmethod
    def _known_employee(cls, v: str) -> str:
        if v not in known_emp_ids():
            raise ValueError("unknown emp_id")
        return v

    @field_validator("note")
    @classmethod
    def _no_markup(cls, v: str) -> str:
        if "<" in v or ">" in v:
            raise ValueError("note must not contain '<' or '>'")
        return v

    @model_validator(mode="after")
    def _date_range(self) -> "TimeOffRequest":
        if self.date_to < self.date_from:
            raise ValueError("date_to must be on or after date_from")
        if (self.date_to - self.date_from).days >= MAX_SPAN_DAYS:
            raise ValueError(f"a request may span at most {MAX_SPAN_DAYS} days")
        return self


class TimeOffRecord(BaseModel):
    id: int
    emp_id: str
    leave_type: str
    date_from: date
    date_to: date
    note: str
    created_at: str


_migrated_urls: set[str] = set()


def _connect() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise HTTPException(status_code=503, detail="database not configured")
    conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
    if url not in _migrated_urls:  # once per cold start; the SQL is idempotent
        apply_migrations(conn)
        conn.commit()
        _migrated_urls.add(url)
    return conn


def _client_hash(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() or (request.client.host if request.client else "")
    salt = os.environ.get("IP_HASH_SALT", "hr-dashboard-demo").encode()
    return hmac.new(salt, ip.encode(), hashlib.sha256).hexdigest()


def _public(row: dict) -> dict:
    return {
        "id": row["id"],
        "emp_id": row["emp_id"],
        "leave_type": row["leave_type"],
        "date_from": row["date_from"],
        "date_to": row["date_to"],
        "note": row["note"],
        "created_at": row["created_at"].isoformat(),
    }


@router.post("/api/time-off", status_code=201, response_model=TimeOffRecord)
def create_time_off(req: TimeOffRequest, request: Request) -> dict:
    client = _client_hash(request)
    with _connect() as conn, conn.cursor() as cur:
        # One writer at a time, so the cap and rate checks cannot race.
        cur.execute("SELECT pg_advisory_xact_lock(4242)")
        cur.execute(
            "SELECT count(*) AS n FROM time_off_requests WHERE client_hash = %s AND created_at > now() - %s",
            (client, RATE_WINDOW),
        )
        if cur.fetchone()["n"] >= RATE_LIMIT:
            raise HTTPException(status_code=429, detail="too many requests, try again in a few minutes")
        cur.execute("SELECT count(*) AS n FROM time_off_requests")
        if cur.fetchone()["n"] >= ROW_CAP:
            raise HTTPException(status_code=409, detail="demo storage is full, it resets daily")
        cur.execute(
            "INSERT INTO time_off_requests (emp_id, leave_type, date_from, date_to, note, client_hash)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
            (req.emp_id, req.leave_type, req.date_from, req.date_to, req.note, client),
        )
        return _public(cur.fetchone())


@router.get("/api/time-off", response_model=list[TimeOffRecord])
def list_time_off() -> list[dict]:
    with _connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM time_off_requests ORDER BY created_at DESC, id DESC LIMIT %s", (LIST_LIMIT,))
        return [_public(r) for r in cur.fetchall()]


@router.get("/api/cron/reset-time-off", include_in_schema=False)
def reset_time_off(authorization: str = Header(default="")) -> dict:
    """Daily wipe, called by Vercel Cron with ``Authorization: Bearer $CRON_SECRET``."""
    secret = os.environ.get("CRON_SECRET", "")
    if not secret or not hmac.compare_digest(authorization, f"Bearer {secret}"):
        raise HTTPException(status_code=401, detail="unauthorized")
    with _connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM time_off_requests")
        return {"deleted": cur.rowcount}
