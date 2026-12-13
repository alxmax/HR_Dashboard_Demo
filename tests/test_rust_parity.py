"""The Rust attrition scorer (simulator/) matches the numpy scorer within 1e-9.

Corpus: the 50 reference employees, 1000 seeded random rows reaching far outside
the reference range, and rows placed exactly on (and one float32 step either
side of) tree thresholds, where a float32/float64 mix-up would flip a branch.
"""
# tested-by: SIM-SCORE-014, PIPE-ATTRITION-003
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import attrition_model  # noqa: E402
from ingest_hr import load_employees  # noqa: E402
from score_attrition_risk import FEATURE_COLS  # noqa: E402

# cargo picks rust-toolchain.toml (pinned version + wasm32 target) from the working directory
CRATE = ROOT / "simulator"
MODEL = json.loads((ROOT / "data" / "attrition_model.json").read_text(encoding="utf-8"))

pytestmark = pytest.mark.skipif(shutil.which("cargo") is None, reason="Rust toolchain not installed")


def rust_raw(lines: list[str]) -> np.ndarray:
    out = subprocess.run(
        ["cargo", "run", "--release", "--quiet", "--bin", "score"], cwd=CRATE,
        input="\n".join(lines) + "\n", capture_output=True, text=True, check=True, timeout=300,
    ).stdout
    return np.array([float(v) for v in out.split()])


WASM = CRATE / "target" / "wasm32-unknown-unknown" / "release" / "hr_sim.wasm"
NODE_HARNESS = r"""
const fs = require("fs");
const wasm = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[1])), {});
const out = [];
for (const line of fs.readFileSync(0, "utf8").trim().split("\n")) {
  const [kind, ...v] = line.trim().split(/\s+/);
  const f = kind === "x" ? wasm.exports.raw_score_x : wasm.exports.raw_score_z;
  out.push(String(f(...v.map(Number))));
}
process.stdout.write(out.join("\n") + "\n");
"""


def wasm_raw(lines: list[str]) -> np.ndarray:
    subprocess.run(
        ["cargo", "build", "--release", "--quiet", "--lib", "--target", "wasm32-unknown-unknown"],
        cwd=CRATE, check=True, timeout=300,
    )
    out = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(WASM)],
        input="\n".join(lines) + "\n", capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    return np.array([float(v) for v in out.split()])


def fmt(kind: str, row) -> str:
    return kind + " " + " ".join(repr(float(v)) for v in row)


def corpus() -> tuple[list[str], np.ndarray]:
    """Rows as harness lines, and the standardized rows numpy should score."""
    X = load_employees()[FEATURE_COLS].to_numpy(dtype=float)
    lines = [fmt("x", r) for r in X]
    Z = [attrition_model.standardize(MODEL, X)]

    rng = np.random.default_rng(42)
    Zr = rng.uniform(-5, 5, size=(1000, 6))
    lines += [fmt("z", r) for r in Zr]
    Z.append(Zr)

    thr_rows = []
    for tree in MODEL["trees"][:20]:
        for f, t, left in zip(tree["feature"], tree["threshold"], tree["left"]):
            if left == -1:
                continue
            t32 = np.float32(t)
            for v in (t, float(t32), float(np.nextafter(t32, np.float32(-np.inf))),
                      float(np.nextafter(t32, np.float32(np.inf)))):
                row = np.zeros(6)
                row[f] = v
                thr_rows.append(row)
    Zt = np.array(thr_rows)
    lines += [fmt("z", r) for r in Zt]
    Z.append(Zt)
    return lines, np.vstack(Z)


def test_rust_raw_scores_match_numpy():
    lines, Z = corpus()
    assert len(lines) >= 1050
    expected = attrition_model.raw_scores(MODEL, Z)
    got = rust_raw(lines)
    assert got.shape == expected.shape
    assert np.max(np.abs(got - expected)) < 1e-9


def test_rust_labels_match_numpy():
    lines, Z = corpus()
    got = rust_raw(lines)
    expected = attrition_model.raw_scores(MODEL, Z)
    lab = lambda raw: [attrition_model.label(s) for s in attrition_model.normalize(MODEL, raw)]  # noqa: E731
    assert lab(got) == lab(expected)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_wasm_raw_scores_match_numpy():
    lines, Z = corpus()
    got = wasm_raw(lines)
    expected = attrition_model.raw_scores(MODEL, Z)
    assert got.shape == expected.shape
    assert np.max(np.abs(got - expected)) < 1e-9
