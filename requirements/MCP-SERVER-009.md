---
id: MCP-SERVER-009
status: confirmed
layer: feature
owner: alxmax
depends_on: [PIPE-ORCHESTRATOR-008]
risk: 1  # read-only and outside the pipeline; the dashboard works without it
---

# MCP server - pipeline artifacts exposed to an LLM client

> The Model Context Protocol (MCP) is a standard by which an LLM client reads
> resources and calls tools from an external server. This server lets such a client
> answer HR questions with the numbers the dashboard shows.

## WHAT — Contract (normative)
Every line in this section is binding.

- `python scripts/mcp_server.py` serves MCP over stdio, from any working directory.
- The server is read-only. Every tool carries the read-only hint.
- No pipeline stage imports this module, so nothing in the demo depends on it.
- The server lists six resources under `hr://` URIs. Each one returns the text of its artifact unchanged.
- The server lists four tools: `hr_who_is_at_risk`, `hr_team_health`, `hr_compliance_gaps` and `hr_upcoming_calendar`.
- The server's instructions and every tool description state the date of the data.
- `hr_who_is_at_risk` returns employees at or above a risk threshold, by default 0.65, sorted by descending risk. A team id narrows the list.
- `hr_team_health` returns the single record of a team.
- `hr_compliance_gaps` returns certifications already expired or expiring within a day window, by default 30 days, sorted by days remaining. It skips a certification with no expiry date.
- `hr_upcoming_calendar` returns the events of the first N days of the calendar window. A category narrows the list.
- An unknown team id is an error that lists the known teams.
- An argument outside a tool's schema is refused with an error that names the argument.
- A missing artifact is an error that names the file and the build command.
- Every tool reads the artifacts the pipeline wrote and recomputes no metric, so an LLM client sees the same numbers as the dashboard.

## HOW — Acceptance (= tests)
- AC-1: Given the server process started from another directory, when a client connects over stdio, then it lists four tools and reads six resources equal to their files.
- AC-2: Given a threshold of 0.5, when `hr_who_is_at_risk` runs, then every returned record scores at least 0.5 and results descend by score.
- AC-3: Given an unknown team id, when a tool that takes a team runs, then the error lists the known teams.
- AC-4: Given each certification type, when `hr_compliance_gaps` runs, then it returns only that certification and skips those with no expiry date.
- AC-5: Given a day count of 1, when `hr_upcoming_calendar` runs, then it returns the events of the first day only.
- AC-6: Given an empty data directory, when a tool or a resource is read, then the error names `build_people_analytics.py`.
- AC-7: Given an argument outside the schema, when a tool runs, then the error names that argument.

## WHERE — Current implementation
- `scripts/mcp_server.py`, with its dependency in `scripts/requirements-mcp.txt`
- `.mcp.json` registers the server for Claude Code

## Notes & limitations
- Decision: tool names use an underscore, because some clients refuse a dot in a tool name.
- Decision: the README, `CLAUDE.md` and the landing page state six resources and four tools; the three action tools on the architecture page are marked as planned.
- Decision: `hr_compliance_gaps` includes already-expired certifications, with negative days, because they are the most urgent gaps.
- Limitation: `hr_compliance_gaps` matches the certification type against the readable label, so renaming a label needs a change here. AC-4 catches it.
