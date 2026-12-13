# TODO

Open items, smallest first. Each names the evidence that makes it a problem.

## Copy and leftovers

- **`arhitectura.html` keeps the old theme and copy.** It still has its own beige/gold light and dark themes and opens in dark (`arhitectura.html:2`, `arhitectura.html:11`) while `dashboard_demo.html` is light-only with a teal accent, and it says "A job runs every 5 minutes" (`arhitectura.html:670`) although `ingest_emails.py` runs once per pipeline build. Move it onto the dashboard's tokens and fix the copy.
- **`data/settings.json` is read by nothing.** `grep -rn settings.json scripts api tests dashboard_demo.html` finds no reader since the Settings modal was removed. Delete it, or give it a reader.
- **The inline intake list is hand-written.** `INTAKE` in `dashboard_demo.html` has 10 rows, and 4 of their senders (alexandra.d, ileana.s, r.diaconu, i.constantin) are not in `data/time_off.csv`. Generate the list from the CSV, then add a drift test like `tests/test_dashboard_drift.py`.
- **`panel.email_foot` is an unused i18n key.** The Advanced email-flow footnote is hard-coded English (`dashboard_demo.html`, `#view-advanced`). Wire the key in, keeping the `data/time_off.csv` code span, or drop it.

## New simulations

- **Proposal: simulate leave-request emails, reports and new hires** in the company simulator, so the Inbox and the calendar can follow a generated company instead of staying on the base company. Write the plan before building it.
