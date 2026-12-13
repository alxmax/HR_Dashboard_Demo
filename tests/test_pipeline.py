# tested-by: PIPE-EMAIL-INTAKE-006, PIPE-INGEST-HR-001, PIPE-CALENDAR-007, PIPE-ORCHESTRATOR-008, MCP-SERVER-009, PIPE-CLUSTER-004, PIPE-TEAM-METRICS-002, PIPE-COMPLIANCE-005
"""Regression tests for the pipeline behaviours decided in the requirements."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_compliance  # noqa: E402
import cluster_team_health  # noqa: E402
import compute_team_metrics  # noqa: E402
import ingest_emails  # noqa: E402
import ingest_hr  # noqa: E402
import mcp_server  # noqa: E402
import sync_calendar  # noqa: E402

LOOKUP = {
    "andrei.pop": {"emp_id": "E001", "full_name": "Andrei Pop"},
    "mihai.pop": {"emp_id": "E002", "full_name": "Mihai Pop"},
    "ana.ionescu": {"emp_id": "E003", "full_name": "Ana Ionescu"},
}


def test_exact_sender_matches_one_employee():
    assert ingest_emails._match_employee("andrei.pop@company.ro", LOOKUP)["emp_id"] == "E001"


def test_unique_surname_still_matches():
    assert ingest_emails._match_employee("a.ionescu@company.ro", LOOKUP)["emp_id"] == "E003"


def test_ambiguous_surname_goes_to_review():
    assert ingest_emails._match_employee("x.pop@company.ro", LOOKUP) is None


def test_external_domain_is_not_trusted():
    assert ingest_emails._match_employee("andrei.pop@gmail.com", LOOKUP) is None


def test_source_names_the_provider_and_never_claims_ocr():
    messages = list(ingest_emails.MockInboxProvider().fetch_unread())
    sources = {m.has_pdf: ingest_emails.parse(m, LOOKUP, "Mock inbox").source for m in messages}
    assert sources == {False: "Mock inbox", True: "Mock inbox + PDF (not read)"}
    csv_text = (ROOT / "data" / "time_off.csv").read_text(encoding="utf-8")
    assert "OCR" not in csv_text and "Gmail" not in csv_text


def test_one_reference_date_for_every_stage():
    assert sync_calendar.REFERENCE_TODAY == ingest_hr.REFERENCE_TODAY.date()


def test_zero_kpi_target_has_no_attainment(tmp_path):
    src = pd.read_csv(ROOT / "sample_data" / "projects.csv")
    src.loc[0, "kpi_target"] = 0
    path = tmp_path / "projects.csv"
    src.to_csv(path, index=False)
    df = ingest_hr.load_projects(path)
    row = df[df["project_id"] == src.loc[0, "project_id"]].iloc[0]
    assert pd.isna(row["kpi_attainment"]) and not row["on_track"]


def test_published_stage_list_names_every_stage():
    stages = [s["stage"] for s in json.loads((ROOT / "data" / "overview.json").read_text(encoding="utf-8"))["pipeline_stages"]]
    assert stages == ["ingest_hr", "compute_team_metrics", "score_attrition_risk", "cluster_team_health",
                      "check_compliance", "ingest_emails", "sync_calendar"]


def test_mcp_names_the_missing_artifact(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_server, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError, match="build_people_analytics"):
        mcp_server.read_resource("hr://attrition")


def test_every_team_gets_one_stable_bucket_with_its_playbook():
    first, second = cluster_team_health.build_recommendations(), cluster_team_health.build_recommendations()
    assert [r["cluster"] for r in first["records"]] == [r["cluster"] for r in second["records"]]
    assert sum(first["summary"]["distribution"].values()) == first["summary"]["n_teams"]
    for r in first["records"]:
        assert r["cluster"] in {"thriving", "steady", "at_risk"}
        assert r["recommended_actions"] == cluster_team_health.CLUSTER_PLAYBOOK[r["cluster"]]["actions"]


def test_team_health_rules_and_their_export():
    """PIPE-CLUSTER-004: the thresholds decide each bucket, and data/ holds the same rules."""
    import json

    rules = json.loads((ROOT / "data" / "team_health_rules.json").read_text(encoding="utf-8"))
    assert rules == cluster_team_health.RULES
    by_team = {t["team_id"]: t for t in compute_team_metrics.build_kpis()["by_team"]}
    got = {r["team_id"]: r["cluster"] for r in cluster_team_health.build_recommendations()["records"]}
    for team_id, t in by_team.items():
        a, o = t["avg_kpi_attainment"], t["on_track_pct"]
        expected = "thriving" if a >= 0.85 and o >= 0.5 else "at_risk" if a < 0.65 or o == 0 else "steady"
        assert got[team_id] == expected, (team_id, a, o)
    assert sorted(got.values()).count("at_risk") >= 1 and "thriving" in got.values()


def test_kpis_have_one_row_per_team():
    kpis = compute_team_metrics.build_kpis()
    teams = pd.read_csv(ROOT / "sample_data" / "teams.csv")
    assert sorted(r["team_id"] for r in kpis["by_team"]) == sorted(teams["team_id"])


@pytest.mark.parametrize("days, status", [(None, "not_required"), (-1, "expired"), (0, "expiring"), (60, "expiring"), (61, "valid")])
def test_certification_status_boundaries(days, status):
    assert check_compliance._cert_status(days) == status


def test_compliance_summary_counts_first_aid_not_required():
    summary = check_compliance.build_compliance()["summary"]
    assert "n_first_aid_not_required" in summary and "n_missing_first_aid" not in summary
