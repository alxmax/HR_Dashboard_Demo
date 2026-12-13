"""Team-health buckets — fixed rules on delivery metrics.

Puts each team in one of three buckets (``thriving`` / ``steady`` /
``at_risk``) from its KPI attainment and the share of its projects on track,
and emits a recommended next action per bucket. The rules are plain thresholds
an HR reader can check by hand; they are exported to data/team_health_rules.json
so the company simulator applies the same ones in the browser.
"""
# implements: PIPE-CLUSTER-004
from __future__ import annotations

import json
from pathlib import Path

from compute_team_metrics import build_kpis

RULES = {
    "features": ["avg_kpi_attainment", "on_track_pct"],
    # thriving: delivers its KPIs and at least half of its projects are on track
    "thriving": {"min_avg_kpi_attainment": 0.85, "min_on_track_pct": 0.5},
    # at_risk: KPI attainment under 65 %, or no project on track
    "at_risk": {"below_avg_kpi_attainment": 0.65, "max_on_track_pct": 0.0},
}


CLUSTER_PLAYBOOK = {
    "thriving": {
        "label": "thriving",
        "headline": "Protect and replicate",
        "actions": [
            "Document playbook for cross-team reuse",
            "Identify retention risks before competitors do",
            "Promote top contributor as mentor for adjacent teams",
        ],
    },
    "steady": {
        "label": "steady",
        "headline": "Unblock and accelerate",
        "actions": [
            "Audit blocked projects; reassign owners where appropriate",
            "Pair with a thriving team for delivery handoff",
            "Increase mid-cycle KPI check-ins from monthly to biweekly",
        ],
    },
    "at_risk": {
        "label": "at_risk",
        "headline": "Intervene now",
        "actions": [
            "Run skip-level 1:1s with every IC this week",
            "Re-scope at-risk projects with executive sponsor",
            "Trigger retention review for top-performers",
        ],
    },
}


def team_bucket(avg_kpi_attainment: float, on_track_pct: float) -> str:
    """The bucket of one team, from the rounded metrics build_kpis() reports."""
    t, r = RULES["thriving"], RULES["at_risk"]
    if avg_kpi_attainment >= t["min_avg_kpi_attainment"] and on_track_pct >= t["min_on_track_pct"]:
        return "thriving"
    if avg_kpi_attainment < r["below_avg_kpi_attainment"] or on_track_pct <= r["max_on_track_pct"]:
        return "at_risk"
    return "steady"


def build_recommendations() -> dict:
    teams = build_kpis()["by_team"]
    records = []
    for team in teams:
        name = team_bucket(team["avg_kpi_attainment"], team["on_track_pct"])
        play = CLUSTER_PLAYBOOK[name]
        records.append(
            {
                "team_id": team["team_id"],
                "team_name": team["team_name"],
                "cluster": name,
                "cluster_headline": play["headline"],
                "recommended_actions": play["actions"],
                "metrics_used": {col: team[col] for col in RULES["features"]},
            }
        )

    records.sort(key=lambda r: r["team_id"])
    summary = {
        "n_teams": len(records),
        "model": "rules",
        "rules": RULES,
        "features": RULES["features"],
        "distribution": {
            name: sum(1 for r in records if r["cluster"] == name)
            for name in ("thriving", "steady", "at_risk")
        },
    }
    return {"summary": summary, "records": records}


def main(out_path: Path | None = None) -> dict:
    out_path = (
        out_path
        or Path(__file__).resolve().parents[1] / "data" / "ai_recommendations.json"
    )
    payload = build_recommendations()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False, sort_keys=True)
    with out_path.with_name("team_health_rules.json").open("w", encoding="utf-8") as f:
        json.dump(RULES, f, sort_keys=True)
    dist = payload["summary"]["distribution"]
    print(
        f"[cluster_team_health] wrote {out_path.name}: "
        f"{dist['thriving']} thriving / {dist['steady']} steady / "
        f"{dist['at_risk']} at-risk"
    )
    return payload


if __name__ == "__main__":
    main()
