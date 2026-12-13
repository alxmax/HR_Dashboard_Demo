# tested-by: API-READ-SCORE-010, PIPE-ATTRITION-003, ARCH-API-001
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import attrition_model  # noqa: E402
from api.index import app  # noqa: E402

client = TestClient(app)
EMPLOYEES = json.loads((ROOT / "data" / "employees.json").read_text(encoding="utf-8"))
ATTRITION = json.loads((ROOT / "data" / "ai_attrition.json").read_text(encoding="utf-8"))
MODEL = json.loads((ROOT / "data" / "attrition_model.json").read_text(encoding="utf-8"))
FEATURES = MODEL["features"]


def _payload(emp: dict) -> dict:
    return {f: emp[f] for f in FEATURES}


def test_numpy_scorer_matches_sklearn():
    pytest.importorskip("sklearn")
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    X = np.array([[e[f] for f in FEATURES] for e in EMPLOYEES], dtype=float)
    Xz = StandardScaler().fit_transform(X)
    iso = IsolationForest(n_estimators=200, contamination=0.2, random_state=42).fit(Xz)
    got = attrition_model.raw_scores(MODEL, attrition_model.standardize(MODEL, X))
    assert np.abs(-iso.score_samples(Xz) - got).max() < 1e-9


def test_numpy_scorer_matches_sklearn_on_tree_thresholds():
    """A row exactly on a threshold must take the branch sklearn takes (float64 compare)."""
    pytest.importorskip("sklearn")
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    X = np.array([[e[f] for f in FEATURES] for e in EMPLOYEES], dtype=float)
    iso = IsolationForest(n_estimators=200, contamination=0.2, random_state=42).fit(
        StandardScaler().fit_transform(X))
    rows = []
    for tree in MODEL["trees"][:20]:
        for f, t, left in zip(tree["feature"], tree["threshold"], tree["left"]):
            if left != -1:
                for v in (t, float(np.float32(t))):
                    row = np.zeros(len(FEATURES))
                    row[f] = v
                    rows.append(row)
    Z = np.array(rows)
    assert np.abs(-iso.score_samples(Z) - attrition_model.raw_scores(MODEL, Z)).max() < 1e-9


@pytest.mark.parametrize("emp", EMPLOYEES, ids=lambda e: e["emp_id"])
def test_score_matches_pipeline_output(emp):
    expected = next(r for r in ATTRITION["records"] if r["emp_id"] == emp["emp_id"])
    r = client.post("/api/score", json=_payload(emp))
    assert r.status_code == 200
    body = r.json()
    assert body["risk_score"] == expected["risk_score"]
    assert body["risk_label"] == expected["risk_label"]
    assert body["top_signals"] == expected["top_signals"]


def test_score_is_deterministic():
    payload = _payload(EMPLOYEES[0])
    assert client.post("/api/score", json=payload).content == client.post("/api/score", json=payload).content


@pytest.mark.parametrize(
    "field,value",
    [("tenure_years", -1), ("comp_ratio", 10), ("perf_score", 6), ("days_since_review", -5),
     ("promotions_count", 99), ("training_hours_ytd", "lots")],
)
def test_score_rejects_out_of_range(field, value):
    payload = _payload(EMPLOYEES[0]) | {field: value}
    assert client.post("/api/score", json=payload).status_code == 422


def test_score_rejects_unknown_and_missing_fields():
    payload = _payload(EMPLOYEES[0])
    assert client.post("/api/score", json=payload | {"salary": 1}).status_code == 422
    payload.pop("perf_score")
    assert client.post("/api/score", json=payload).status_code == 422


def test_read_endpoints():
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/employees").json() == EMPLOYEES
    assert client.get("/api/employees/E001").json()["full_name"] == EMPLOYEES[0]["full_name"]
    assert client.get("/api/employees/E999").status_code == 404
    assert len(client.get("/api/teams").json()) == 8


def test_docs_served():
    assert client.get("/api/docs").status_code == 200
    assert "/api/score" in client.get("/api/openapi.json").json()["paths"]


def test_runtime_dependencies_exclude_training_stack():
    names = {
        line.split(";")[0].split("[")[0].split("<")[0].split(">")[0].split("=")[0].strip().lower()
        for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    assert {"fastapi", "numpy", "psycopg"} <= names
    assert not names & {"scikit-learn", "sklearn", "pandas"}
