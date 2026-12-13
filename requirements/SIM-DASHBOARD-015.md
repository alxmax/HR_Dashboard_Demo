---
id: SIM-DASHBOARD-015
status: confirmed
layer: feature
owner: alxmax
satisfies: [SYS-HR-INSIGHT-001]
depends_on: [SIM-COMPANY-013]
risk: 3  # simulated data beside live API panels; a leaked id would write a real row
---

# Simulator in the dashboard - one data path, isolated from the live API

> The dashboard renders a simulated company through the same function it uses for
> the pipeline snapshot, says clearly when the data is simulated, and keeps the
> live API out of simulated mode. Opening the page from disk still works.

## WHAT — Contract (normative)
Every line in this section is binding.

- All rendering reads its data through one function, `setSnapshot(data)`, which derives every aggregate (`TOPLINE`, label counts, bench counts, team buckets) from the rows and then re-renders. The default load calls it with the inlined pipeline snapshot.
- After "Generate", the Overview, Employees and Teams tabs show the simulated company; Calendar and Inbox keep the base company and say so.
- The header reads "Simulated (seed N)" while a simulated company is shown, and a "Back to base company" control restores the inlined snapshot.
- While a simulated company is shown, the what-if scorer and the leave-request form are disabled, and no request to `/api/*` carries a simulated id.
- In simulated mode the risk column is labelled "deviation vs. the reference company", and the page shows how many rows were clipped to 0 or 1.
- The WebAssembly module is inlined as base64 in the one classic `<script>` block and instantiated from bytes, with no ES module and no fetch.
- When WebAssembly cannot be instantiated, the base company renders as before and the Generate control is disabled with a visible message.
- The inlined base64 equals the committed build output byte for byte, and `dashboard_demo.html` stays at or under 700 KB.

## HOW — Acceptance (= tests)
- AC-1: Given the dashboard served over http with a generated company shown, when the visitor uses every control, then no `/api/*` request carries a simulated id and no POST is sent.
- AC-2: Given `WebAssembly` undefined, when the page loads from disk, then every tab renders from the inlined data, the Generate control is disabled, and the console shows no error.
- AC-3: Given a generated company, when each KPI on Overview is read, then it equals the value recomputed from the simulated employees, and the headcount equals the number of rows.
- AC-4: Given the committed crate, when CI rebuilds the wasm, then its base64 equals the inlined blob, and a changed `data/attrition_model.json` fails the embedded-hash check.
- AC-5: Given the page with no visitor interaction, when `tests/test_dashboard_drift.py` runs, then it passes unchanged.

## WHERE — Current implementation
- `dashboard_demo.html`: `setSnapshot()` (SNAPSHOT section), the COMPANY SIMULATOR section, the API lockout in `renderLeavePanel` / `renderScorePanel`, and the inlined module in `simWasmBase64()`.
- `scripts/embed_wasm.py`: builds `simulator/` for wasm32 and writes or checks the inlined base64.
- `simulator/src/lib.rs`: the `adverse_z_x` and `*_sha256_ptr` exports the page and the tests read.

## Notes & limitations
- Content confirmed by the owner on 2026-12-13; implemented on 2026-12-13.
- Measured: the wasm32 module with the attrition and cluster models and the generator is 356 KB, 475 KB as base64; the page is 638 KB.
- Bench status is not simulated (the pipeline has no bench computation; `BENCH_BY_EMP` is inline data), so in simulated mode the Bench panel shows dashes and says so.
- Deriving every aggregate from the rows changed one base-company number: the Retention panel and the sidebar's attrition watch now count 6 high-risk rows (they showed a hard-coded 4 that disagreed with the KPI card and the drill-down list). The inline risk labels themselves differ from `data/ai_attrition.json` on 27 of 50 rows; resyncing them is a separate change.
- The module is rebuilt with `python scripts/embed_wasm.py`; `simulator/.cargo/config.toml` remaps source paths so a Windows and a Linux build are byte-identical.
