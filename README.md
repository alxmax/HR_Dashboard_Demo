# HR Analytics Pipeline

**[▶ Live demo](https://hr-dashboard-alxmax.vercel.app/dashboard_demo.html)** · [API docs](https://hr-dashboard-alxmax.vercel.app/api/docs) · [Architecture](https://hr-dashboard-alxmax.vercel.app/arhitectura.html) · [Run locally](#run-from-a-clean-checkout) · [![CI](https://github.com/alxmax/HR_Dashboard_Demo/actions/workflows/ci.yml/badge.svg)](https://github.com/alxmax/HR_Dashboard_Demo/actions/workflows/ci.yml)

**HR analytics end to end: a Python ML pipeline (attrition risk, team-health buckets, email intake), a FastAPI + Postgres backend, and a bilingual single-file dashboard that uses both.**

![Dashboard overview](docs/img/dashboard.png)

Self-contained HR analytics dashboard with a real Python pipeline behind it.
Double-click `dashboard_demo.html` to open — no server, no build step. All data is mock.

## Decisions I made

- **Deterministic pipeline, enforced in CI.** Every model has a fixed `random_state`, every JSON is written with `sort_keys=True`, and CI runs the pipeline twice and fails if the output differs.
- **Single-file dashboard that works offline and live.** No framework, no bundler. Data is inlined, so it renders instantly and opens by double-click under `file://`; on the live site it also calls the FastAPI backend (badge in the header shows *Live API* or *Offline snapshot*). A CI test fails if the inlined snapshot drifts from the API data.
- **Unsupervised ML that fits the data.** With no labelled attrition history, IsolationForest flags outliers on six signals (tenure, pay ratio, performance, time since review, promotions, training hours); two fixed thresholds on delivery put each team in a health bucket.
- **Idempotent email intake.** Rows are keyed by a hash of the message-id, so re-running never duplicates a leave request; the inbox provider is an interface, ready for Gmail or Microsoft Graph.
- **Built for a non-technical reader.** EN/RO toggle, a clean light layout with left navigation, a Legend tab with plain-language definitions, and a drill-down behind every number.
- **AI-agent ready.** An MCP server lets Claude, or any MCP client, read the HR data and ask it questions. Its tests drive the real process with the official SDK client.
- **Train offline, serve light.** scikit-learn stays in the pipeline; the API scores with a numpy port of the exported IsolationForest (identical scores, tested). Measured on Vercel: cold start 1.8 s instead of 7.0 s with scikit-learn in the function.
- **A public write endpoint, guarded.** `POST /api/time-off` validates every field server-side, rate-limits per visitor, caps the table and wipes it daily; previews write to their own database branch.

## What this is

A people-operations dashboard built as a portfolio piece. It demonstrates:

- A reproducible Python pipeline (pandas + scikit-learn)
- Two AI modules — **attrition risk** (IsolationForest) and **team-health buckets** (fixed thresholds on KPI attainment and on-track projects)
- An **email-automation workflow** — incoming leave requests are parsed and written to a CSV that the dashboard consumes
- An **Outlook calendar sidebar** — full-month view with meeting integration; teal for training days, gold intensity gradient for busy/light days
- An **MCP server** (`scripts/mcp_server.py`) — 6 read-only HR data resources + 4 query tools over stdio, built on the official Python SDK (3 action tools are designed, not implemented)
- A **single-file dashboard** with full drill-down, English/Romanian toggle, and zero external runtime dependencies
- A bilingual **architecture explainer page** (`arhitectura.html`) — pipeline diagram, automation stages, and MCP layer in one page

## Open the dashboard

```
double-click dashboard_demo.html
```

The HTML ships with all data inlined as JS constants. Works under `file://` (no local server required).

On Windows, `run_people_pipeline.bat` will rebuild data from the CSV inputs and open the dashboard.

## Tabs

| Tab | What's in it |
|---|---|
| **Overview** | Top KPIs, attainment gauge, retention risk, bench risk, team performance |
| **People** | Full employee table with retention signal, compliance status, next step |
| **Teams** | Per-team cards with KPIs and AI-recommended actions |
| **Inbox** | Leave requests: recent intake, items needing review, a request form, people missing time logs |
| **Legend** | Plain-language definitions for every metric and term in the dashboard |
| **Advanced** | For IT, set apart at the bottom of the menu: the company simulator, the what-if attrition score against the live API, the email-automation flow and the architecture map |

Click any number, row, or card to drill into the underlying records via a side drawer.
Bottom of the left menu: the `EN / RO` toggle, persistent.

## Pipeline

```
sample_data/*.csv (50 employees · 8 teams · 15 projects)
        │
        ▼
scripts/ingest_hr.py                  ← parse CSVs + derive columns
        │
        ├─► compute_team_metrics.py   → data/kpis.json
        ├─► score_attrition_risk.py   → data/ai_attrition.json     (IsolationForest)
        ├─► cluster_team_health.py    → data/ai_recommendations.json (threshold rules)
        ├─► check_compliance.py       → data/compliance.json       (cert expiry + labor-law)
        └─► ingest_emails.py          → data/time_off.csv          (mock inbox → parser → CSV)
        │
        ▼
scripts/build_people_analytics.py     ← orchestrator (single command)
```

One command rebuilds every artifact:

```
python scripts/build_people_analytics.py
```

Two runs from a clean state produce byte-identical output. Fixed `random_state` on every sklearn module, `sort_keys=True` on every JSON dump, idempotent email intake keyed by message-id hash.

## Email automation

`scripts/ingest_emails.py` demonstrates an inbox → CSV pipeline ready to swap in a real provider:

- `InboxProvider` protocol — `MockInboxProvider` for the demo; replace with Gmail API or Microsoft Graph in production
- Regex parser for leave types and date ranges; PDF attachments are flagged, not read (no OCR)
- Romanian + English keyword classification (medical / vacation / training / personal)
- Append-only CSV with full JSON audit log in `data/time_off_audit.jsonl`
- Idempotent: re-running the pipeline never duplicates rows (keyed on a sha1 of the message-id)

The dashboard's **Inbox** tab surfaces the resulting state — recent intake, parser-flagged items needing review, and people whose missing time logs don't line up with a known leave.

## Ask the data from Claude (MCP)

```bash
pip install -r scripts/requirements-mcp.txt   # Python 3.10+
```

Claude Code finds the server through `.mcp.json` when it is started in this folder. For Claude Desktop, add this to `claude_desktop_config.json`, with your own path:

```json
{
  "mcpServers": {
    "hr-analytics": {
      "command": "python",
      "args": ["/path/to/HR_Dashboard_Demo/scripts/mcp_server.py"]
    }
  }
}
```

| Tool | Answers |
|---|---|
| `hr_who_is_at_risk(threshold, team_id?)` | "Who should I schedule a 1:1 with?" |
| `hr_team_health(team_id)` | "How is team T02 doing, and what should we change?" |
| `hr_compliance_gaps(within_days, cert_type)` | "Whose first-aid certificate needs renewal?" |
| `hr_upcoming_calendar(days, category?)` | "What trainings are coming up?" |

The server only reads the files in `data/`. They are a snapshot, so the server tells the client its date.

## Stack

| Layer | Tech | Hosted on |
|---|---|---|
| Data / ML pipeline | Python 3.11 · pandas · scikit-learn (IsolationForest) | runs locally and in CI |
| Backend API | FastAPI · pydantic · numpy-only model serving · psycopg | Vercel serverless (Frankfurt) |
| Database | Postgres | Neon (separate production and preview branches) |
| Frontend | vanilla HTML / CSS / JS (no framework, no build step) | Vercel; static mirror on [GitHub Pages](https://alxmax.github.io/HR_Dashboard_Demo/) (offline snapshot, no backend) |
| CI | GitHub Actions: determinism check, API and database tests against a Postgres service, secret scan | — |
| AI integration | Model Context Protocol (MCP) server · official Python SDK · stdio | runs locally, started by the client |

## Repository layout

```
.
├── dashboard_demo.html             # self-contained dashboard
├── arhitectura.html                # bilingual architecture / workflow explainer
├── run_people_pipeline.bat         # Windows launcher
├── README.md
├── CLAUDE.md                       # context for AI coding assistants
├── sample_data/                    # CSV inputs (raw)
│   ├── employees.csv               # 50 rows, 17 columns
│   ├── teams.csv                   # 8 teams
│   └── projects.csv                # 15 projects
├── scripts/                        # Python pipeline
│   ├── ingest_hr.py
│   ├── compute_team_metrics.py
│   ├── score_attrition_risk.py
│   ├── cluster_team_health.py
│   ├── check_compliance.py
│   ├── ingest_emails.py
│   ├── mcp_server.py               # MCP server (6 resources + 4 tools)
│   └── build_people_analytics.py
└── data/                           # generated artifacts
    ├── employees.json
    ├── teams.json
    ├── projects.json
    ├── kpis.json
    ├── ai_attrition.json
    ├── ai_recommendations.json
    ├── compliance.json
    ├── overview.json
    └── time_off.csv
```

## Sample input

```
emp_id | full_name      | role                    | tenure | comp_ratio | perf_score | risk
E001   | Andrei Pop     | Senior Backend Engineer | 4.2    | 1.05       | 4.3        | low
E008   | Diana Lupu     | Junior Backend Engineer | 0.3    | 0.82       | 3.1        | high
```

E001 lands in the low-risk bucket (tenure long, comp at-market, perf high). E008 hits the high-risk bucket on three signals — very short tenure, comp below market, and below-target performance. Same model, same seed, same output every run.

## Run from a clean checkout

```bash
pip install -r scripts/requirements.txt   # pipeline: pandas + scikit-learn
python scripts/build_people_analytics.py
# then double-click dashboard_demo.html

pip install -r requirements.txt -r scripts/requirements-mcp.txt pytest httpx   # API + MCP server
python -m pytest tests
```
