---
id: DB-TIME-OFF-STORE-012
status: confirmed
level: code
layer: bus
owner: alxmax
satisfies: [ARCH-API-001]
---

# Leave-request table and its idempotent migration

> One table, created by idempotent SQL that the API applies on its first database
> request per cold start, so no one handles the database credentials locally.

## Description
Every bullet below is binding.
- `time_off_requests` stores id, emp_id, leave_type, date_from, date_to, note, client_hash and created_at.
- The database itself rejects a leave type outside Medical, Vacation, Training and Personal, a `date_to` before `date_from`, and a note longer than 280 characters.
- Every file in `db/*.sql` is idempotent and is applied in filename order.
- The API applies the migrations once per cold start and per database URL, before its first query.
- `python db/migrate.py` applies the same files to `$DATABASE_URL` and exits with an error when it is not set.

## Cases
CASE-1
  Given  a database without the table
  When   the first `GET /api/time-off` arrives
  Then   the table is created and the response is an empty list
CASE-2
  Given  a database that already has the table
  When   the migrations run again
  Then   they succeed and the existing rows are unchanged
CASE-3
  Given  the table
  When   a row with `date_to` before `date_from` is inserted directly in SQL
  Then   the database rejects it with a check violation
CASE-4
  Given  no `DATABASE_URL` in the environment
  When   `python db/migrate.py` runs
  Then   it exits non-zero and names the missing variable
