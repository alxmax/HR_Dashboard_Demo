---
id: API-TIME-OFF-011
status: confirmed
level: code
layer: feature
owner: alxmax
satisfies: [ARCH-API-001]
depends_on: [DB-TIME-OFF-STORE-012]
risk: 3  # a public, unauthenticated write endpoint
---

# Leave requests: public write endpoint with validation and abuse limits

> `POST /api/time-off` and `GET /api/time-off` on a public demo with no login, so every
> guard is part of the contract.

## Description
Every bullet below is binding.
- `POST /api/time-off` stores a request and returns it with status 201; `GET /api/time-off` lists the latest 50, newest first.
- A request is rejected with status 422 when `emp_id` is not in `data/employees.json`, `leave_type` is not Medical, Vacation, Training or Personal, `date_to` is before `date_from`, the range spans 60 days or more, `note` exceeds 280 characters or contains `<` or `>`, or a field is unknown or missing.
- A client may store at most 5 requests per 10 minutes; the sixth returns status 429.
- The table holds at most 200 rows; a request beyond that returns status 409.
- The cap and rate checks run under one advisory lock, so concurrent requests cannot exceed either limit.
- The client's IP address is stored only as a salted HMAC, and no response includes it.
- `GET /api/cron/reset-time-off` deletes every row when called with `Authorization: Bearer $CRON_SECRET` and returns status 401 otherwise; Vercel Cron calls it daily at 03:00 UTC.
- Without `DATABASE_URL`, both endpoints return status 503.

## Cases
CASE-1
  Given  a valid request from one client
  When   it is posted and the list is read
  Then   the response is 201 and the list holds that request without any client hash
CASE-2
  Given  five stored requests from one client within 10 minutes
  When   the same client posts a sixth
  Then   the response is 429, and a request from another client is still accepted
CASE-3
  Given  200 stored rows
  When   any client posts a valid request
  Then   the response is 409
CASE-4
  Given  a note containing `<script>`
  When   it is posted
  Then   the response is 422 and nothing is stored
CASE-5
  Given  a reset call with no or a wrong bearer token
  When   it reaches `/api/cron/reset-time-off`
  Then   the response is 401 and the rows remain
CASE-6
  Given  no `DATABASE_URL` in the environment
  When   a valid request is posted
  Then   the response status is 503
