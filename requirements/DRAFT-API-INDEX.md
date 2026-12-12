---
id: DRAFT-API-INDEX
status: draft
level: code
layer: feature
owner: auto
level_source: auto
satisfies: [ARCH-API-001]
depends_on: []
risk: 1  # auto-baseline — author triage hint, not read by the engine
---

# index

> DRAFT extracted from api/index.py. Describes observed behavior, not validated intent.

## Description
Every bullet below is binding.
<!-- Name the subject, write in present tense, one statement per bullet, at most 3 sentences and 150 words. -->
- TODO: the observed behavior (characterization — correctness UNVERIFIED).

## Verify intent (open questions for the human)
- Observed at `api/index.py:23`: `import attrition_model # noqa: E402` silences a check. Intended, or a bug the check found?
- Observed at `api/index.py:24`: `from api._time_off import router as time_off_router # noq...` silences a check. Intended, or a bug the check found?
- Observed at `api/index.py:82`: `raise HTTPException(status_code=404, detail=f"employee {e...` is an unnamed number. What does it stand for, and in what unit?

## Cases (= tests)
- characterization: current behavior captured, correctness UNVERIFIED

## Context (non-binding)
**Current implementation**
- api/index.py

Observed surface (auto, non-binding — an authoring hint, not the contract):
- module: HR Dashboard REST API (FastAPI), deployed as a Vercel Python function.
- `def _load(name)`
- `class ScoreRequest`
- `class Signal`
- `class ScoreResponse`
- `def health()`
- `def employees()`
- `def employee(emp_id)`
- `def teams()`
- `def score(req)`
