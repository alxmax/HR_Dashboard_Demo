---
id: PIPE-EMAIL-INTAKE-006
status: confirmed
layer: feature
owner: alxmax
depends_on: []
risk: 3  # matches a leave request to a named employee; a wrong match writes a wrong record
---

# Email intake - inbox messages parsed into time-off rows

> Turns leave-request emails into `data/time_off.csv` rows. An `InboxProvider`
> protocol (a small interface with one `fetch_unread` method) abstracts the mail
> source, so the parser runs without network access.

## WHAT — Contract (normative)
Every line in this section is binding.

- `main()` turns unread inbox messages into rows in `data/time_off.csv`, one row per message.
- The provider supplies messages: `MockInboxProvider` yields the ten demo messages, and a Gmail or Microsoft Graph provider drops in without touching the parser.
- `_intake_id()` keys each row by the first twelve hex characters of the SHA-1 of the message id, prefixed with `intake-`.
- `append_rows()` skips a message whose `intake_id` already appears in the CSV, so re-running the job never double-ingests.
- `_classify_type()` matches subject and body against English and Romanian keyword sets.
- Keyword sets are tried in the order medical, vacation, training, personal. The first hit wins.
- `_classify_type()` returns `Unknown` when no keyword set matches.
- `_extract_dates()` reads the first `YYYY-MM-DD` to `YYYY-MM-DD` range it finds, accepting `to`, an arrow, a dash, `until` or `pana la` as the separator.
- `_match_employee()` matches the local part of the sender address against the employee directory, and rejects any sender outside the `company.ro` domain.
- When only the loose surname match applies and it finds more than one employee, `_match_employee()` returns no employee, so the row goes to `needs_review` instead of guessing.
- `parse()` marks a row `needs_review`, with a stated reason, in three cases: unknown sender, unreadable date range, or unclassified leave type.
- `parse()` marks every other row `parsed`.
- `source` records the provider's `name` (`Mock inbox` for `MockInboxProvider`), followed by ` + PDF (not read)` when the message carries a PDF attachment.
- Every newly written row is also appended to `data/time_off_audit.jsonl` with an ingest timestamp.

## HOW — Acceptance (= tests)
- AC-1: Given a CSV already written by a first run, when `main()` runs again, then it adds no rows.
- AC-2: Given a message from a sender outside `company.ro`, when it is parsed, then its status is `needs_review` and the note names the sender.
- AC-3: Given a body reading `Concediu medical 2026-05-02 -> 2026-05-05`, when it is parsed, then `leave_type` is `Medical`, `date_from` is 2026-05-02 and `date_to` is 2026-05-05.
- AC-4: Given a known sender and no parsable date range, when the message is parsed, then its status is `needs_review`.
- AC-5: Given a message whose `has_pdf` is true, when it is parsed, then `source` is `Gmail API + OCR`.
- AC-6: Given two employees sharing a surname, when a sender matches only that surname, then no employee is matched and the row is `needs_review`.

## WHERE — Current implementation
- `scripts/ingest_emails.py`

## Notes & limitations
- No OCR runs: `has_pdf` is a flag on the mock message and no attachment is ever read, which `source` now says (` + PDF (not read)`).
- The CSV is append-only. A row corrected by hand is not reconciled on the next run, because idempotency keys on the message id alone.
- Decision: the audit log keeps a wall-clock timestamp. The file is git-ignored and excluded from the determinism check.
- Decision 2026-12-13: `source` named the Gmail API and OCR for every row although only the mock provider exists and no attachment is read. It now names the provider, so the dashboard's Source column states where a row really came from.
