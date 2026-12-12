---
id: DRAFT-API-TIME-OFF
status: draft
level: code
layer: feature
owner: auto
level_source: auto
satisfies: [ARCH-API-001]
depends_on: []
risk: 0  # auto-baseline — author triage hint, not read by the engine
---

# _time_off

> DRAFT extracted from api/_time_off.py. Describes observed behavior, not validated intent.

## Description
Every bullet below is binding.
<!-- Name the subject, write in present tense, one statement per bullet, at most 3 sentences and 150 words. -->
- TODO: the observed behavior (characterization — correctness UNVERIFIED).

## Verify intent (open questions for the human)
- Observed at `api/_time_off.py:94`: `raise HTTPException(status_code=503, detail="database not...` is an unnamed number. What does it stand for, and in what unit?
- Observed at `api/_time_off.py:95`: `conn = psycopg.connect(url, row_factory=dict_row, connect...` is an unnamed number. What does it stand for, and in what unit?
- Observed at `api/_time_off.py:122`: `@router.post("/api/time-off", status_code=201, response_m...` is an unnamed number. What does it stand for, and in what unit?
- Observed at `api/_time_off.py:133`: `raise HTTPException(status_code=429, detail="too many req...` is an unnamed number. What does it stand for, and in what unit?
- Observed at `api/_time_off.py:136`: `raise HTTPException(status_code=409, detail="demo storage...` is an unnamed number. What does it stand for, and in what unit?
- Observed at `api/_time_off.py:157`: `raise HTTPException(status_code=401, detail="unauthorized")` is an unnamed number. What does it stand for, and in what unit?

## Cases (= tests)
- characterization: current behavior captured, correctness UNVERIFIED

## Context (non-binding)
**Current implementation**
- api/_time_off.py

Observed surface (auto, non-binding — an authoring hint, not the contract):
- module: POST/GET /api/time-off: leave requests stored in Postgres (Neon).
- `def known_emp_ids()`
- `class TimeOffRequest`
- `class TimeOffRecord`
- `def _connect()`
- `def _client_hash(request)`
- `def _public(row)`
- `def create_time_off(req, request)`
- `def list_time_off()`
- `def reset_time_off(authorization)`
