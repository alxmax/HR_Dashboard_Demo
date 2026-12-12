---
id: API-READ-SCORE-010
status: confirmed
level: code
layer: feature
owner: alxmax
satisfies: [ARCH-API-001]
depends_on: [PIPE-ATTRITION-003]
---

# Read endpoints and live attrition scoring

> `GET` endpoints return the pipeline's JSON artifacts unchanged. `POST /api/score`
> scores one employee against the model the pipeline trained and exported.

## Description
Every bullet below is binding.
- `GET /api/health` returns `{"status": "ok"}` with status 200.
- `GET /api/employees` returns `data/employees.json` unchanged, and `GET /api/teams` returns `data/teams.json` unchanged.
- `GET /api/employees/{emp_id}` returns that employee, or status 404 when no employee has that id.
- `POST /api/score` accepts exactly the six model features; an unknown or missing field, or a value outside its range, returns status 422.
- The accepted ranges are tenure 0 to 45 years, pay ratio 0.3 to 3.0, performance 1 to 5, days since review 0 to 1000, promotions 0 to 20 and training hours 0 to 500.
- `POST /api/score` returns `risk_score` rounded to 3 decimals and clipped to 0 to 1, `risk_label`, and the three strongest `top_signals`, computed by `scripts/attrition_model.py` from `data/attrition_model.json`.
- The model is never refit on request input, so the same request always returns the same response.
- Interactive documentation is served at `/api/docs` and the OpenAPI schema at `/api/openapi.json`.

## Cases
CASE-1
  Given  each of the 50 employees' six features
  When   they are posted to `/api/score`
  Then   `risk_score`, `risk_label` and `top_signals` equal that employee's record in `data/ai_attrition.json`
CASE-2
  Given  a score request with `perf_score` 6, or with an extra field `salary`
  When   it is posted
  Then   the response status is 422
CASE-3
  Given  the same score request sent twice
  When   both responses are compared
  Then   their bodies are byte-identical
CASE-4
  Given  employee id `E999`
  When   `/api/employees/E999` is requested
  Then   the response status is 404
CASE-5
  Given  a score request missing `perf_score`
  When   it is posted
  Then   the response status is 422
CASE-6
  Given  the running API
  When   `/api/docs` and `/api/openapi.json` are requested
  Then   both return 200 and the schema lists `/api/score`
