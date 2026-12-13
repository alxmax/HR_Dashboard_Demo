---
id: SIM-SCORE-014
status: confirmed
layer: feature
owner: alxmax
satisfies: [SYS-HR-INSIGHT-001]
depends_on: [PIPE-ATTRITION-003]
risk: 3  # a risk label on a simulated person; a wrong branch flips the label
---

# Simulator risk score - the attrition model ported to Rust, adverse deviations only

> The company simulator scores its fictional employees in the browser with a Rust
> port of the numpy scorer, compiled to WebAssembly. It reads the model the
> pipeline exported and never retrains it.

## WHAT — Contract (normative)
Every line in this section is binding.

- `simulator/build.rs` turns `data/attrition_model.json` into Rust constants at build time and embeds the file's sha256 as `MODEL_SHA256`; the model is never refit.
- The Rust raw score equals `scripts/attrition_model.py` within 1e-9, in the native and the wasm32 builds, because both cast inputs to float32 and compare them with float64 thresholds, as scikit-learn does.
- For a simulated employee only adverse deviations count: before scoring, a standardized feature in the favourable direction is set to 0, the reference mean.
- The adverse directions are: tenure lower, comp ratio lower, performance lower, days since review higher, promotions lower and training hours lower.
- The score is normalized against the reference company's `raw_min` and `raw_max`, clipped to 0 to 1, and labelled with the thresholds of PIPE-ATTRITION-003.
- The base company keeps the two-sided, cohort-relative score of PIPE-ATTRITION-003; the adverse-only score applies to simulated companies only.
- `simulator/rust-toolchain.toml` pins the Rust version and the `wasm32-unknown-unknown` target.
- The WebAssembly module exports `raw_score_x` (raw features) and `raw_score_z` (standardized features), each taking six numbers, so the page needs no glue code.

## HOW — Acceptance (= tests)
- AC-1: Given the 50 reference rows, 1000 seeded rows from -5 to 5 standard deviations, and rows on and one float32 step either side of tree thresholds, when the native Rust scorer and `scripts/attrition_model.py` score them, then raw scores differ by less than 1e-9.
- AC-2: Given the same corpus, when the wasm32 build scores it under Node.js, then raw scores differ from numpy by less than 1e-9.
- AC-3: Given the same corpus, when both raw scores are normalized and labelled, then every label is equal.
- AC-4: Given a row 2 SD better than the reference on every feature, when it is scored adverse-only, then its label is `low`; given a row 2 SD worse, then its label is `high`.
- AC-5: Given scores 0.66, 0.659, 0.40 and 0.399, when they are labelled, then the labels are `high`, `medium`, `medium` and `low`.

## WHERE — Current implementation
- `simulator/build.rs`
- `simulator/src/score.rs`
- `simulator/src/lib.rs`
- `simulator/src/bin/score.rs`

## Notes & limitations
- Decision: adverse-only scoring (option A), so a company better than the reference everywhere reads as low risk instead of anomalous. Measured on the exported model: a row 2 SD better on every feature scores 0.988 two-sided and 0.210 adverse-only; a row 2 SD worse scores 0.744 under both.
- Decision: the base company keeps the two-sided score so its snapshot, the API and the drift test stay unchanged. Measured on the reference company, adverse-only would give 1 `high`, 7 `medium` and 42 `low`, against 4, 14 and 32 two-sided.
- The threshold rows of AC-1 found that the numpy scorer compared in float32 under NumPy 2 while scikit-learn compares in float64; `scripts/attrition_model.py` now casts back to float64, and `tests/test_api.py` checks it against scikit-learn on threshold rows.
- `hours_worked_ytd` is not a model feature, so overtime alone does not raise risk.
