# implements: API-READ-SCORE-010, ARCH-API-001
"""HR Dashboard REST API (FastAPI), deployed as a Vercel Python function.

Serves the pipeline's artifacts from ``data/``, scores attrition risk with the
numpy-only model in ``scripts/attrition_model.py`` (no scikit-learn at runtime,
see that module's docstring), and stores leave requests in Postgres
(``api/_time_off.py``).
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import attrition_model  # noqa: E402
from api._time_off import router as time_off_router  # noqa: E402

app = FastAPI(
    title="HR Dashboard API",
    version="1.0.0",
    description="Mock HR data and a live attrition-risk scorer. All data is fictional.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.include_router(time_off_router)


@lru_cache(maxsize=None)
def _load(name: str):
    with (DATA / name).open(encoding="utf-8") as f:
        return json.load(f)


class ScoreRequest(BaseModel):
    """One employee's model inputs. Ranges reject impossible values."""

    model_config = ConfigDict(extra="forbid")

    tenure_years: float = Field(ge=0, le=45, examples=[0.3])
    comp_ratio: float = Field(ge=0.3, le=3.0, examples=[0.82])
    perf_score: float = Field(ge=1, le=5, examples=[3.1])
    days_since_review: int = Field(ge=0, le=1000, examples=[140])
    promotions_count: int = Field(ge=0, le=20, examples=[0])
    training_hours_ytd: float = Field(ge=0, le=500, examples=[12])


class Signal(BaseModel):
    feature: str
    z: float


class ScoreResponse(BaseModel):
    risk_score: float = Field(description="0 = typical, 1 = most anomalous in the reference population")
    risk_label: str
    top_signals: list[Signal]


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/employees")
def employees() -> list[dict]:
    return _load("employees.json")


@app.get("/api/employees/{emp_id}")
def employee(emp_id: str) -> dict:
    for row in _load("employees.json"):
        if row["emp_id"] == emp_id:
            return row
    raise HTTPException(status_code=404, detail=f"employee {emp_id} not found")


@app.get("/api/teams")
def teams() -> list[dict]:
    return _load("teams.json")


@app.post("/api/score", response_model=ScoreResponse)
def score(req: ScoreRequest) -> dict:
    """Score one employee against the model trained on the reference population.

    The model is never refit on user input, so the same request always returns
    the same score.
    """
    model = _load("attrition_model.json")
    names = model["features"]
    x = np.array([[float(getattr(req, n)) for n in names]])
    xz = attrition_model.standardize(model, x)
    value = round(float(attrition_model.normalize(model, attrition_model.raw_scores(model, xz))[0]), 3)
    return {
        "risk_score": value,
        "risk_label": attrition_model.label(value),
        "top_signals": attrition_model.top_features(xz[0], names),
    }
