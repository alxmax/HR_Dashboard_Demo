"""Numpy-only attrition scorer, shared by the pipeline and the API.

``score_attrition_risk.fit()`` trains the IsolationForest with scikit-learn and
exports it as a plain dict (``data/attrition_model.json``). This module scores
rows from that dict with numpy alone, so the API never imports scikit-learn
(measured: sklearn adds ~1.5 s to a serverless cold start).

The math mirrors ``IsolationForest.score_samples``: a row's path length in each
tree is the depth of the leaf it lands in plus the average path length of the
samples left in that leaf; the score is ``2 ** (-mean_path / c(max_samples))``.
"""
# implements: PIPE-ATTRITION-003
from __future__ import annotations

import numpy as np

EULER_GAMMA = 0.5772156649015329


def average_path_length(n: int) -> float:
    """Average path length of an unsuccessful search in a BST of ``n`` nodes."""
    if n <= 1:
        return 0.0
    if n == 2:
        return 1.0
    return 2.0 * (np.log(n - 1.0) + EULER_GAMMA) - 2.0 * (n - 1.0) / n


def standardize(model: dict, X: np.ndarray) -> np.ndarray:
    return (X - np.asarray(model["scaler_mean"])) / np.asarray(model["scaler_scale"])


def raw_scores(model: dict, Xz: np.ndarray) -> np.ndarray:
    """Anomaly score per row, equal to ``-IsolationForest.score_samples(Xz)``."""
    # sklearn casts inputs to float32, then compares them with float64 thresholds.
    # Back to float64 here: NumPy 2 would compare float32 <= float in float32.
    X32 = np.asarray(Xz, dtype=np.float32).astype(np.float64)
    depths = np.zeros(len(X32))
    for tree in model["trees"]:
        left, right = tree["left"], tree["right"]
        feature, threshold, leaf_path = tree["feature"], tree["threshold"], tree["leaf_path"]
        for i, row in enumerate(X32):
            node = 0
            while left[node] != -1:
                node = left[node] if row[feature[node]] <= threshold[node] else right[node]
            depths[i] += leaf_path[node]
    denominator = len(model["trees"]) * average_path_length(model["max_samples"])
    return 2.0 ** (-depths / denominator)


def normalize(model: dict, raw: np.ndarray) -> np.ndarray:
    """Map raw scores onto [0, 1] using the training population's min and max."""
    lo, hi = model["raw_min"], model["raw_max"]
    if hi <= lo:
        return np.zeros_like(raw)
    return np.clip((raw - lo) / (hi - lo), 0.0, 1.0)


def label(score: float) -> str:
    if score >= 0.66:
        return "high"
    if score >= 0.40:
        return "medium"
    return "low"


def top_features(row: np.ndarray, names: list[str]) -> list[dict]:
    top_idx = np.argsort(-np.abs(row))[:3]
    return [{"feature": names[i], "z": round(float(row[i]), 2)} for i in top_idx]
