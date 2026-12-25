# tested-by: MCP-SERVER-009
"""The MCP server, driven by the SDK's own client.

One test starts the real process and talks to it over stdio, as Claude Desktop does.
The others connect in-process.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from mcp import Client, MCPError, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_server  # noqa: E402


def _ask(use, server=None):
    async def go():
        async with Client(server or mcp_server.build_server()) as client:
            return await use(client)
    return asyncio.run(asyncio.wait_for(go(), 60))


def _call(name, **arguments):
    return _ask(lambda client: client.call_tool(name, arguments))


def _rows(name, **arguments):
    result = _call(name, **arguments)
    assert not result.is_error, result.content
    return result.structured_content["result"]


def _error(name, **arguments):
    result = _call(name, **arguments)
    assert result.is_error
    return result.content[0].text


def _read_error(uri, server=None):
    async def use(client):        # caught here: outside the client it arrives in an ExceptionGroup
        with pytest.raises(MCPError) as refused:
            await client.read_resource(uri)
        return str(refused.value)
    return _ask(use, server)


def _data(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def test_the_process_answers_over_stdio(tmp_path):  # verifies: MCP-SERVER-009#AC-1
    async def use(client):
        tools = (await client.list_tools()).tools
        resources = (await client.list_resources()).resources
        texts = {str(r.uri): (await client.read_resource(str(r.uri))).contents[0].text for r in resources}
        risky = await client.call_tool("hr_who_is_at_risk", {})
        return client.instructions, tools, resources, texts, risky

    # cwd elsewhere: a desktop client does not start the server from the repo root
    process = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "scripts" / "mcp_server.py")], cwd=str(tmp_path))
    instructions, tools, resources, texts, risky = _ask(use, process)
    build_date = _data("overview.json")["build_date"]
    assert build_date in instructions
    assert {t.name for t in tools} == {
        "hr_who_is_at_risk", "hr_team_health", "hr_compliance_gaps", "hr_upcoming_calendar"}
    assert all(t.annotations.read_only_hint and build_date in t.description for t in tools)
    assert len(resources) == 6
    for r in mcp_server.RESOURCES:
        assert texts[r["uri"]] == (ROOT / r["path"]).read_text(encoding="utf-8")
    assert risky.structured_content["result"]


def test_risk_is_filtered_and_sorted():  # verifies: MCP-SERVER-009#AC-2
    rows = _rows("hr_who_is_at_risk", threshold=0.5)
    scores = [r["risk_score"] for r in rows]
    assert scores == sorted(scores, reverse=True) and min(scores) >= 0.5
    assert len(rows) == sum(r["risk_score"] >= 0.5 for r in _data("ai_attrition.json")["records"])
    team = _rows("hr_who_is_at_risk", threshold=0, team_id="T01")
    assert team and {r["team_id"] for r in team} == {"T01"}


def test_team_health_returns_the_one_record():
    result = _call("hr_team_health", team_id="T02")
    assert result.structured_content == next(
        r for r in _data("ai_recommendations.json")["records"] if r["team_id"] == "T02")


@pytest.mark.parametrize("tool", ["hr_team_health", "hr_who_is_at_risk"])
def test_an_unknown_team_is_an_error_that_lists_the_teams(tool):  # verifies: MCP-SERVER-009#AC-3
    text = _error(tool, team_id="T99")
    assert "Unknown team_id: T99" in text and "T01" in text


def test_every_certification_type_finds_its_own_label():  # verifies: MCP-SERVER-009#AC-4
    labels = {"medical": "Periodic medical check", "safety": "Occupational safety",
              "first_aid": "First aid", "management": "Management training"}
    everything = _rows("hr_compliance_gaps", within_days=10_000)
    assert all(c["days_until_expiry"] is not None for c in everything)
    for cert_type, label in labels.items():
        rows = _rows("hr_compliance_gaps", within_days=10_000, cert_type=cert_type)
        assert rows and {c["kind"] for c in rows} == {label}
        assert len(rows) == sum(c["kind"] == label for c in everything)


def test_gaps_keep_the_expired_ones_first():
    days = [c["days_until_expiry"] for c in _rows("hr_compliance_gaps")]
    assert days == sorted(days) and days[0] < 0 and days[-1] <= 30


def test_the_calendar_is_cut_by_day_and_category():  # verifies: MCP-SERVER-009#AC-5
    first = _data("calendar.json")["days"][0]
    assert _rows("hr_upcoming_calendar", days=1) == [
        {"date": first["iso_date"], **e} for e in first["events"]]
    assert {e["category"] for e in _rows("hr_upcoming_calendar", category="training")} == {"training"}


@pytest.mark.parametrize("tool, arguments", [
    ("hr_who_is_at_risk", {"threshold": 2}),
    ("hr_compliance_gaps", {"cert_type": "driving"}),
    ("hr_upcoming_calendar", {"days": 0}),
])
def test_an_argument_outside_the_schema_is_refused(tool, arguments):  # verifies: MCP-SERVER-009#AC-7
    assert next(iter(arguments)) in _error(tool, **arguments)


def test_a_missing_artifact_names_the_build_command(monkeypatch, tmp_path):  # verifies: MCP-SERVER-009#AC-6
    server = mcp_server.build_server()
    monkeypatch.setattr(mcp_server, "ROOT", tmp_path)
    result = _ask(lambda client: client.call_tool("hr_who_is_at_risk", {}), server)
    assert result.is_error and "build_people_analytics.py" in result.content[0].text
    assert "build_people_analytics.py" in _read_error("hr://attrition", server)


def test_an_unknown_uri_is_refused():
    assert "hr://salaries" in _read_error("hr://salaries")
