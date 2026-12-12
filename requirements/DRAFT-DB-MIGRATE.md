---
id: DRAFT-DB-MIGRATE
status: draft
level: code
layer: feature
owner: auto
level_source: auto
satisfies: [ARCH-DB-001]
depends_on: []
risk: 0  # auto-baseline — author triage hint, not read by the engine
---

# migrate

> DRAFT extracted from db/migrate.py. Describes observed behavior, not validated intent.

## Description
Every bullet below is binding.
<!-- Name the subject, write in present tense, one statement per bullet, at most 3 sentences and 150 words. -->
- TODO: the observed behavior (characterization — correctness UNVERIFIED).

## Verify intent (open questions for the human)
- TODO: anything that looks like an accident (swallowed error, magic constant, dead branch) — intended, or a bug to fix?

## Cases (= tests)
- characterization: current behavior captured, correctness UNVERIFIED

## Context (non-binding)
**Current implementation**
- db/migrate.py

Observed surface (auto, non-binding — an authoring hint, not the contract):
- module: Apply db/*.sql in filename order. Every file is idempotent.
- `def apply(conn)`
- `def migrate(url)`
