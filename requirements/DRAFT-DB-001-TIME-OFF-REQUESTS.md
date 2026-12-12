---
id: DRAFT-DB-001-TIME-OFF-REQUESTS
status: draft
level: code
layer: feature
owner: auto
level_source: auto
satisfies: [ARCH-DB-001]
depends_on: []
risk: 0  # auto-baseline — author triage hint, not read by the engine
---

# 001_time_off_requests

> DRAFT extracted from db/001_time_off_requests.sql. Describes observed behavior, not validated intent.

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
- db/001_time_off_requests.sql

In `db/001_time_off_requests.sql`, swallowed errors, unnamed numbers and dead code were not looked for, because no parser reads this language.
