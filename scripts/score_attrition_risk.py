"""Attrition risk scorer — IsolationForest on engineered HR features.

For each employee, produces:
  - ``risk_score`` in [0, 1] (higher = more anomalous / at risk)
  - ``risk_label`` in {low, medium, high}
  - top three contributing features (signed standardized values)

Determinism: fixed ``random_state``, sorted output by ``emp_id``.
"""
# implements: PIPE-ATTRITION-003
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.ensemble._iforest import _average_path_length
from sklearn.preprocessing import StandardScaler

import attrition_model
from ingest_hr import load_employees

FEATURE_COLS = [
    "tenure_years",
    "comp_ratio",
    "perf_score",
    "days_since_review",
    "promotions_count",
    "training_hours_ytd",
]
RANDOM_STATE = 42


def fit(emp) -> dict:
    """Train the scaler + IsolationForest and export them as a plain dict.

    The dict is everything ``attrition_model`` needs to score a row with numpy
    alone: scaler parameters, each tree's nodes, and the population's raw-score
    range used to normalise scores onto [0, 1].
    """
    X = emp[FEATURE_COLS].to_numpy(dtype=float)
    scaler = StandardScaler()
    Xz = scaler.fit_transform(X)

    iso = IsolationForest(
        n_estimators=200,
        contamination=0.2,
        random_state=RANDOM_STATE,
    )
    iso.fit(Xz)
    if iso._max_features != X.shape[1]:
        raise ValueError("feature subsampling is not supported by attrition_model")

    trees = []
    for est in iso.estimators_:
        t = est.tree_
        leaf_path = t.compute_node_depths() + _average_path_length(t.n_node_samples) - 1.0
        is_leaf = t.children_left == -1
        trees.append(
            {
                "left": t.children_left.tolist(),
                "right": t.children_right.tolist(),
                "feature": t.feature.tolist(),
                "threshold": t.threshold.tolist(),
                "leaf_path": np.where(is_leaf, leaf_path, 0.0).tolist(),
            }
        )

    model = {
        "features": FEATURE_COLS,
        "random_state": RANDOM_STATE,
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "max_samples": int(iso.max_samples_),
        "trees": trees,
    }
    raw = attrition_model.raw_scores(model, Xz)
    model["raw_min"], model["raw_max"] = float(raw.min()), float(raw.max())
    return model


def build_attrition(model: dict | None = None) -> dict:
    emp = load_employees()
    model = model or fit(emp)
    Xz = attrition_model.standardize(model, emp[FEATURE_COLS].to_numpy(dtype=float))
    norm = attrition_model.normalize(model, attrition_model.raw_scores(model, Xz))

    rows = []
    for i, (_, employee) in enumerate(emp.iterrows()):
        score = float(round(norm[i], 3))
        rows.append(
            {
                "emp_id": employee["emp_id"],
                "full_name": employee["full_name"],
                "team_id": employee["team_id"],
                "risk_score": score,
                "risk_label": attrition_model.label(score),
                "top_signals": attrition_model.top_features(Xz[i], FEATURE_COLS),
            }
        )

    rows.sort(key=lambda r: r["emp_id"])
    summary = {
        "n_employees": len(rows),
        "n_high_risk": sum(1 for r in rows if r["risk_label"] == "high"),
        "n_medium_risk": sum(1 for r in rows if r["risk_label"] == "medium"),
        "n_low_risk": sum(1 for r in rows if r["risk_label"] == "low"),
        "model": "IsolationForest",
        "features": FEATURE_COLS,
        "random_state": RANDOM_STATE,
    }
    return {"summary": summary, "records": rows}


def main(out_path: Path | None = None) -> dict:
    out_path = (
        out_path
        or Path(__file__).resolve().parents[1] / "data" / "ai_attrition.json"
    )
    model = fit(load_employees())
    payload = build_attrition(model)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False, sort_keys=True)
    with out_path.with_name("attrition_model.json").open("w", encoding="utf-8") as f:
        json.dump(model, f, sort_keys=True)
    print(
        f"[score_attrition_risk] wrote {out_path.name}: "
        f"{payload['summary']['n_high_risk']} high / "
        f"{payload['summary']['n_medium_risk']} medium / "
        f"{payload['summary']['n_low_risk']} low"
    )
    return payload


if __name__ == "__main__":
    main()
