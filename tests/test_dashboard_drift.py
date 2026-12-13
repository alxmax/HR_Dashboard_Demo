# tested-by: API-READ-SCORE-010
"""The dashboard ships an inlined snapshot of the data; the API serves data/*.json.

These tests fail when the two drift apart, so the 'Offline snapshot' and the
'Live API' views of the same employee always agree.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "dashboard_demo.html").read_text(encoding="utf-8")
API_EMPLOYEES = {e["emp_id"]: e for e in json.loads((ROOT / "data" / "employees.json").read_text(encoding="utf-8"))}
API_TEAMS = {t["team_id"]: t for t in json.loads((ROOT / "data" / "teams.json").read_text(encoding="utf-8"))}

ROW = re.compile(r'\{id:"(E\d+)",name:"([^"]+)",role:"[^"]*",team:"(T\d+)",dept:"[^"]*",tenure:([\d.]+),perf:([\d.]+),comp:([\d.]+)')
INLINE = {m[0]: m for m in ROW.findall(HTML)}


def test_inline_snapshot_covers_every_employee():
    assert set(INLINE) == set(API_EMPLOYEES)


def test_inline_values_match_api_data():
    mismatches = []
    for emp_id, (_, name, team, tenure, perf, comp) in INLINE.items():
        api = API_EMPLOYEES[emp_id]
        expected = (api["full_name"], api["team_id"], api["tenure_years"], api["perf_score"], api["comp_ratio"])
        got = (name, team, float(tenure), float(perf), float(comp))
        if got != expected:
            mismatches.append((emp_id, got, expected))
    assert mismatches == []


def test_inline_teams_exist_in_api_data():
    assert {m[2] for m in INLINE.values()} <= set(API_TEAMS)


def test_dashboard_fetches_only_same_origin_api():
    targets = re.findall(r'api\("([^"`]+)', HTML) + re.findall(r'api\(`([^`]+)`', HTML)
    assert targets and all(t.startswith("/api/") for t in targets)
    assert HTML.count("fetch(") == 1 and "fetch(path" in HTML
    assert "./data/" not in HTML


RISK_ROW = re.compile(r'\{id:"(E\d+)",[^\n]*?risk:"(\w+)",score:([\d.]+),signals:\[([^\]]*)\]\}')
SIGNAL = re.compile(r'\{feature:"(\w+)",z:(-?[\d.]+)\}')
ATTRITION = {r["emp_id"]: r for r in json.loads((ROOT / "data" / "ai_attrition.json").read_text(encoding="utf-8"))["records"]}


def test_inline_risk_matches_the_pipeline():
    """Label, score and top signals in the page equal data/ai_attrition.json, which /api/score reproduces."""
    rows = RISK_ROW.findall(HTML)
    assert {r[0] for r in rows} == set(ATTRITION)
    mismatches = []
    for emp_id, label, score, signals in rows:
        rec = ATTRITION[emp_id]
        got = (label, float(score), [(f, float(z)) for f, z in SIGNAL.findall(signals)])
        expected = (rec["risk_label"], rec["risk_score"], [(s["feature"], s["z"]) for s in rec["top_signals"]])
        if got != expected:
            mismatches.append((emp_id, got, expected))
    assert mismatches == []


TEAM_ROW = re.compile(r'\{id:"(T\d+)",name:"([^"]+)",dept:"(\w+)",headcount:(\d+),avg_perf:([\d.]+),attainment:([\d.]+),'
                      r'cluster:"(\w+)",headline:"([^"]*)",actions:\[([^\]]*)\]\}')
KPI_TEAMS = {t["team_id"]: t for t in json.loads((ROOT / "data" / "kpis.json").read_text(encoding="utf-8"))["by_team"]}
RECO = {r["team_id"]: r for r in json.loads((ROOT / "data" / "ai_recommendations.json").read_text(encoding="utf-8"))["records"]}


def test_inline_teams_match_the_pipeline():
    """Team metrics, bucket and playbook in the page equal data/kpis.json and data/ai_recommendations.json."""
    rows = TEAM_ROW.findall(HTML)
    assert {r[0] for r in rows} == set(KPI_TEAMS)
    mismatches = []
    for team_id, name, dept, headcount, perf, attainment, cluster, headline, actions in rows:
        k, r = KPI_TEAMS[team_id], RECO[team_id]
        got = (name, dept, int(headcount), float(perf), float(attainment), cluster, headline, json.loads(f"[{actions}]"))
        expected = (k["team_name"], k["department"], k["headcount"], k["avg_perf_score"], k["avg_kpi_attainment"],
                    r["cluster"], r["cluster_headline"], r["recommended_actions"])
        if got != expected:
            mismatches.append((team_id, got, expected))
    assert mismatches == []
