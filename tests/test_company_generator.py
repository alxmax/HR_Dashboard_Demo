"""The company generator (simulator/) against the pipeline it imitates.

- the wasm32 build writes byte-identical JSON to the native build (AC-2);
- a generated company has every column of sample_data/*.csv (AC-5);
- run through the real pipeline code, every simulated team lands in the bucket
  the Rust port chose, and the adverse-only risk from wasm matches numpy.
"""
# tested-by: SIM-COMPANY-013, SIM-SCORE-014, PIPE-CLUSTER-004
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "simulator"  # cargo picks rust-toolchain.toml from the working directory
sys.path.insert(0, str(ROOT / "scripts"))
import attrition_model  # noqa: E402
import compute_team_metrics  # noqa: E402
import ingest_hr  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("cargo") is None, reason="Rust toolchain not installed")
SCENARIOS = ["reference", "healthy", "burnout", "high_turnover"]
CASES = [("reference", 1, 50), ("healthy", 7, 10), ("burnout", 42, 133), ("high_turnover", 4_000_000_000, 500)]
ATTRITION = json.loads((ROOT / "data" / "attrition_model.json").read_text(encoding="utf-8"))
CLUSTER = json.loads((ROOT / "data" / "cluster_model.json").read_text(encoding="utf-8"))
WASM = CRATE / "target" / "wasm32-unknown-unknown" / "release" / "hr_sim.wasm"

NODE_HARNESS = r"""
const fs = require("fs");
const wasm = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[1])), {});
const req = JSON.parse(fs.readFileSync(0, "utf8"));
const out = { companies: [], risks: [] };
for (const [scenario, seed, n] of req.companies) {
  const len = wasm.exports.generate(scenario, seed, n);
  const bytes = new Uint8Array(wasm.exports.memory.buffer, wasm.exports.output_ptr(), len);
  out.companies.push(new TextDecoder().decode(bytes));
}
for (const x of req.rows) out.risks.push(wasm.exports.adverse_risk_x(...x));
process.stdout.write(JSON.stringify(out));
"""


def native(scenario: str, seed: int, n: int) -> str:
    return subprocess.run(
        ["cargo", "run", "--release", "--quiet", "--bin", "generate", "--", scenario, str(seed), str(n)],
        cwd=CRATE, capture_output=True, text=True, check=True, timeout=300,
    ).stdout.strip()


def wasm(companies: list, rows: list) -> dict:
    subprocess.run(["cargo", "build", "--release", "--quiet", "--lib", "--target", "wasm32-unknown-unknown"],
                   cwd=CRATE, check=True, timeout=300)
    req = {"companies": [[SCENARIOS.index(s), seed, n] for s, seed, n in companies], "rows": rows}
    out = subprocess.run(["node", "-e", NODE_HARNESS, str(WASM)], input=json.dumps(req),
                         capture_output=True, text=True, check=True, timeout=120).stdout
    return json.loads(out)


def features(e: dict, as_of) -> list:
    import pandas as pd
    days = (as_of - pd.Timestamp(e["last_review_date"])).days
    return [e["tenure_years"], e["comp_ratio"], e["perf_score"], days, e["promotions_count"], e["training_hours_ytd"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_wasm_matches_native_byte_for_byte_and_adverse_risk_matches_numpy():
    company = json.loads(native("burnout", 42, 133))
    rows = [features(e, ingest_hr.REFERENCE_TODAY) for e in company["employees"]]
    out = wasm(CASES + [("reference", 1, 9)], rows)
    for case, got in zip(CASES, out["companies"]):
        assert got == native(*case), case
    assert out["companies"][-1] == "", "headcount 9 must produce no company"

    adv = np.array([-1, -1, -1, 1, -1, -1])
    z = attrition_model.standardize(ATTRITION, np.array(rows, dtype=float))
    z = np.where(z * adv > 0, z, 0.0)
    expected = attrition_model.normalize(ATTRITION, attrition_model.raw_scores(ATTRITION, z))
    assert np.max(np.abs(np.array(out["risks"]) - expected)) < 1e-9


def test_generated_company_has_every_csv_column_and_no_reference_name():
    company = json.loads(native("reference", 3, 60))
    assert company["as_of"] == ingest_hr.REFERENCE_TODAY.strftime("%Y-%m-%d")
    for table, key in (("employees", "employees"), ("teams", "teams"), ("projects", "projects")):
        with open(ROOT / "sample_data" / f"{table}.csv", newline="", encoding="utf-8") as f:
            header = next(csv.reader(f))
        for row in company[key]:
            assert set(header) <= set(row), (table, set(header) - set(row))
    reference_names = {r["full_name"] for r in csv.DictReader(open(ROOT / "sample_data" / "employees.csv", encoding="utf-8"))}
    assert not reference_names & {e["full_name"] for e in company["employees"]}


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c[0]}-{c[1]}-{c[2]}")
def test_pipeline_code_puts_each_simulated_team_in_the_rust_bucket(case, tmp_path):
    company = json.loads(native(*case))
    for name, rows in (("employees", company["employees"]), ("teams", company["teams"]), ("projects", company["projects"])):
        with open(ROOT / "sample_data" / f"{name}.csv", newline="", encoding="utf-8") as f:
            header = next(csv.reader(f))
        with open(tmp_path / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
            w.writeheader()
            w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)
    tables = ingest_hr.HRTables(
        employees=ingest_hr.load_employees(tmp_path / "employees.csv"),
        teams=ingest_hr.load_teams(tmp_path / "teams.csv"),
        projects=ingest_hr.load_projects(tmp_path / "projects.csv"),
    )
    by_team = compute_team_metrics.build_kpis(tables)["by_team"]
    mean, scale = np.array(CLUSTER["scaler_mean"]), np.array(CLUSTER["scaler_scale"])
    centroids = np.array(CLUSTER["centroids"])
    rust = {t["team_id"]: t["cluster"] for t in company["teams"]}
    assert len(by_team) == len(rust)
    for t in by_team:
        x = np.array([t[f] for f in CLUSTER["features"]])
        nearest = int(np.argmin(((centroids - (x - mean) / scale) ** 2).sum(axis=1)))
        assert CLUSTER["names"][nearest] == rust[t["team_id"]], t["team_id"]
