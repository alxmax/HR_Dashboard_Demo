---
id: SIM-COMPANY-013
status: confirmed
layer: feature
owner: alxmax
satisfies: [SYS-HR-INSIGHT-001]
depends_on: [SIM-SCORE-014, PIPE-CLUSTER-004]
risk: 3  # a simulated company shown beside a real backend; a leaked ID would write a real row
---

# Company simulator - generate a fictional company from a scenario and a seed

> A Rust crate, compiled to WebAssembly, generates a whole fictional company from a
> scenario, a seed and a headcount, with the same shape as the pipeline's data.
> Nothing is retrained and nothing leaves the browser.

## WHAT — Contract (normative)
Every line in this section is binding.

- The visitor picks a scenario, a seed (an integer from 0 to 2^32-1) and a headcount (an integer from 10 to 500).
- Four scenarios exist: `reference`, `healthy`, `burnout` and `high_turnover`. Each one is a fixed shift, written in the crate, of the six model features away from the reference company (the 50 employees in `sample_data/employees.csv`).
- `reference` draws each feature from the reference company's mean and standard deviation; the other three shift those draws in the direction their name states.
- `generate(scenario, seed, headcount)` returns employees with every column of `sample_data/employees.csv`, teams with every column of `sample_data/teams.csv` and projects with every column of `sample_data/projects.csv`.
- Every simulated employee id has the form `S0001` onwards and every simulated team id the form `ST01` onwards, so no simulated id can equal a real one.
- Names come from a fixed synthetic list in the crate; no name belongs to a real employee.
- The same `(scenario, seed, headcount)` produces byte-identical output, serialized as JSON with sorted keys, in two runs, in the native and the wasm32 builds, and in Chrome and Firefox. The random number generator is a named, pinned algorithm implemented in the crate.
- Simulated employees are scored by SIM-SCORE-014.
- Each simulated team is assigned the bucket of the nearest centroid exported by the pipeline (PIPE-CLUSTER-004), after standardizing with the exported scaler; KMeans is never refit.

## HOW — Acceptance (= tests)
- AC-1: Given each scenario over seeds 1 to 5 at headcount 50, when the adverse-only risks are computed, then `healthy` has at most 4 `high` and `burnout` more than 4 `high` in every seed, `high_turnover`'s mean risk exceeds the `reference` mean for the same seed by at least 0.08, and the gap between the `healthy` and `burnout` mean risk exceeds twice the larger seed-to-seed standard deviation.
- AC-2: Given the same `(scenario, seed, headcount)`, when `generate` runs twice, natively and in wasm32, then the sorted-key JSON is byte-identical.
- AC-3: Given headcount 9 or 501, when `generate` is called, then it returns an error.
- AC-4: Given a generated company, when every id is read, then each employee id matches `^S\d{4}$` and each team id matches `^ST\d{2}$`.
- AC-5: Given a generated company, when its columns are compared with the CSV headers in `sample_data/`, then every column is present.

## WHERE — Current implementation
- `simulator/src/company.rs`
- `simulator/src/teams.rs`
- `simulator/src/rng.rs`
- `simulator/src/date.rs`
- `simulator/src/json.rs`
- `simulator/src/bin/generate.rs`

## Notes & limitations
- Measured, seeds 1 to 5 at headcount 50 (high count, mean risk): `reference` 0 to 1, 0.30 to 0.33; `healthy` 0, 0.24 to 0.26; `burnout` 11 to 16, 0.57 to 0.59; `high_turnover` 1 to 3, 0.41 to 0.44.
- Decision (2026-12-13): `high_turnover` is judged on mean risk, not on `high` counts. The exported IsolationForest weights tenure, pay and promotions weakly (each scores at most 0.30 alone, even 3 SD adverse), so a turnover profile reads mostly `medium`. It shifts tenure, comp ratio and promotions down, review gaps up and training down; performance is left alone so it does not copy `burnout`.
- Decision (2026-12-13): simulated teams use the pipeline's cluster model unchanged, so they rarely or never land in `at_risk` (see the limitation in PIPE-CLUSTER-004). Fixing the clustering is a separate change because it also changes the base company's buckets.
- The normal draws are the sum of 12 uniforms minus 6, so every draw uses exact arithmetic and the native and wasm32 builds agree bit for bit.
- The `burnout` scenario expresses itself through review gaps, training and performance, because `hours_worked_ytd` is not a model feature.
- Out of scope here, to be specified separately: adding single employees, simulated incoming emails and simulated reports.
