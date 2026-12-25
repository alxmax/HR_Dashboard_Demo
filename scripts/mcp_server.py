"""Model Context Protocol (MCP) server: the pipeline's artifacts for an LLM client.

Speaks MCP over stdio and is read-only. Every answer comes from the files the
pipeline wrote, so a client sees the same numbers as the dashboard.

    pip install -r scripts/requirements-mcp.txt
    python scripts/mcp_server.py

A client starts the process itself; README.md has the configuration. Nothing here
may print to stdout: that stream carries the protocol.
"""
# implements: MCP-SERVER-009
from __future__ import annotations

import json
from functools import partial
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

ROOT = Path(__file__).resolve().parents[1]

RESOURCES = [
    {
        "uri": "hr://employees",
        "name": "Employee directory",
        "mime_type": "application/json",
        "description": "Every employee with role, team, tenure, pay ratio and performance score.",
        "path": "data/employees.json",
    },
    {
        "uri": "hr://attrition",
        "name": "Retention-risk scores",
        "mime_type": "application/json",
        "description": "IsolationForest anomaly score [0..1] per employee, with top contributing features.",
        "path": "data/ai_attrition.json",
    },
    {
        "uri": "hr://teams",
        "name": "Team health",
        "mime_type": "application/json",
        "description": "Per-team bucket from fixed thresholds (thriving / steady / at_risk) and its recommended actions.",
        "path": "data/ai_recommendations.json",
    },
    {
        "uri": "hr://compliance",
        "name": "Certification compliance",
        "mime_type": "application/json",
        "description": "Certification expiry and labor-law overtime flag per employee.",
        "path": "data/compliance.json",
    },
    {
        "uri": "hr://calendar",
        "name": "Calendar window",
        "mime_type": "application/json",
        "description": "14-day window of HR calendar events.",
        "path": "data/calendar.json",
    },
    {
        "uri": "hr://inbox",
        "name": "Leave requests",
        "mime_type": "text/csv",
        "description": "Leave requests parsed from the email inbox.",
        "path": "data/time_off.csv",
    },
]


def _read_artifact(name: str, path: str) -> str:
    file = ROOT / path
    if not file.exists():
        raise ResourceError(
            f"{name} is not built yet: {path} is missing. "
            "Run `python scripts/build_people_analytics.py` first."
        )
    return file.read_text(encoding="utf-8")


def read_resource(uri: str) -> str:
    """Resolve an `hr://...` URI to the text of its artifact."""
    for r in RESOURCES:
        if r["uri"] == uri:
            return _read_artifact(uri, r["path"])
    raise ResourceError(f"Unknown resource URI: {uri}")


def _records(uri: str) -> list[dict[str, Any]]:
    return json.loads(read_resource(uri))["records"]


def _check_team(team_id: str) -> None:
    known = sorted(r["team_id"] for r in _records("hr://teams"))
    if team_id not in known:
        raise ToolError(f"Unknown team_id: {team_id}. Known teams: {', '.join(known)}")


TeamId = Annotated[str, Field(description="Team id, e.g. T01.")]


def who_is_at_risk(
    threshold: Annotated[float, Field(ge=0, le=1, description="Lowest risk score to include.")] = 0.65,
    team_id: TeamId | None = None,
) -> list[dict[str, Any]]:
    """Employees whose retention-risk score is at or above a threshold, highest first.

    Use for flight risk, attrition, or who to schedule a 1:1 with. The score marks
    how unusual a profile is, not the probability that the person leaves."""
    rows = [r for r in _records("hr://attrition") if r["risk_score"] >= threshold]
    if team_id is not None:
        _check_team(team_id)
        rows = [r for r in rows if r["team_id"] == team_id]
    return sorted(rows, key=lambda r: -r["risk_score"])


def team_health(team_id: TeamId) -> dict[str, Any]:
    """One team's health bucket, the metrics behind it and its recommended actions."""
    _check_team(team_id)
    return next(r for r in _records("hr://teams") if r["team_id"] == team_id)


def compliance_gaps(
    within_days: Annotated[int, Field(ge=0, description="Days after the data's date.")] = 30,
    cert_type: Literal["medical", "safety", "first_aid", "management", "any"] = "any",
) -> list[dict[str, Any]]:
    """Certifications already expired or expiring within N days, most overdue first.

    Use for any "who needs renewal" question. Negative days mean already expired."""
    wanted = "" if cert_type == "any" else cert_type.replace("_", " ")
    out = [
        {"emp_id": r["emp_id"], "full_name": r["full_name"], **c}
        for r in _records("hr://compliance")
        for c in r["certifications"]
        if c["days_until_expiry"] is not None
        and c["days_until_expiry"] <= within_days
        and wanted in c["kind"].lower()
    ]
    return sorted(out, key=lambda c: c["days_until_expiry"])


def upcoming_calendar(
    days: Annotated[int, Field(ge=1, le=14, description="Days from the data's date.")] = 14,
    category: Literal["all_hands", "training", "review", "leave", "onboarding", "interview"] | None = None,
) -> list[dict[str, Any]]:
    """HR calendar events in the first N days of the window, optionally of one category."""
    window = json.loads(read_resource("hr://calendar"))["days"][:days]
    return [
        {"date": day["iso_date"], **event}
        for day in window
        for event in day["events"]
        if category is None or event["category"] == category
    ]


TOOLS = {
    "hr_who_is_at_risk": who_is_at_risk,
    "hr_team_health": team_health,
    "hr_compliance_gaps": compliance_gaps,
    "hr_upcoming_calendar": upcoming_calendar,
}


def build_server() -> MCPServer:
    """The server with every resource and tool registered.

    The data is a snapshot, so its date goes into the instructions and into each tool's
    description: a client may show the model only the second."""
    overview = json.loads(_read_artifact("The dataset", "data/overview.json"))
    as_of = f"Data as of {overview['build_date']}; count days from that date, not from today."
    server = MCPServer(
        "hr-analytics",
        instructions=f"Read-only HR analytics for a fictional company. {as_of}",
        log_level="WARNING",
    )
    for r in RESOURCES:
        server.resource(
            r["uri"], name=r["name"], description=r["description"], mime_type=r["mime_type"]
        )(partial(read_resource, r["uri"]))
    for name, fn in TOOLS.items():
        server.tool(
            name=name,
            description=f"{fn.__doc__}\n\n{as_of}",
            annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
        )(fn)
    return server


if __name__ == "__main__":
    build_server().run("stdio")
