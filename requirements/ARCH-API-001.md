---
id: ARCH-API-001
status: confirmed
level: architecture
layer: feature
owner: alxmax
satisfies: [SYS-HR-INSIGHT-001]
---

# Backend API: read, score and store leave requests

> One FastAPI application deployed as a single Vercel Python function, backed by one
> Postgres table. It groups the read and scoring endpoints, the leave-request
> endpoints and their storage.

## Description
Every bullet below is binding.
- The API serves employees, teams and attrition scores from the pipeline's artifacts. [[API-READ-SCORE-010]]
- The API stores and lists leave requests in Postgres behind validation and abuse limits. [[API-TIME-OFF-011]]
- The API creates the leave-request table itself on a database that does not have it yet. [[DB-TIME-OFF-STORE-012]]
- The API never imports scikit-learn at runtime.

## Cases
CASE-1
  Given  the deployed function
  When   its dependency set is listed
  Then   it contains fastapi, numpy and psycopg, and no scikit-learn or pandas
CASE-2
  Given  a fresh Postgres database with no tables
  When   the first request reaches a leave-request endpoint
  Then   the table exists and the request is answered
