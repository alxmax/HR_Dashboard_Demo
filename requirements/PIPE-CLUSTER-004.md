---
id: PIPE-CLUSTER-004
status: confirmed
layer: feature
owner: alxmax
depends_on: [PIPE-TEAM-METRICS-002]
risk: 2
---

# Team-health buckets - three buckets from fixed delivery thresholds

> Two thresholds on delivery put each team in one of three health buckets, and
> each bucket carries a fixed playbook of actions written by a human. The rules
> are plain enough for an HR reader to check by hand, and the simulator applies
> the same ones.

## WHAT — Contract (normative)
Every line in this section is binding.

- `build_recommendations()` assigns every team one of three health buckets: `thriving`, `steady` or `at_risk`.
- The bucket reads two team metrics from `build_kpis()`, as rounded there: average KPI attainment and on-track share.
- `thriving`: average KPI attainment at least 0.85 and on-track share at least 0.5.
- `at_risk`: average KPI attainment under 0.65, or on-track share 0. Every other team is `steady`.
- Each team inherits its bucket headline and three recommended actions from the fixed `CLUSTER_PLAYBOOK` table.
- Each record repeats the two metrics used, so a reader can see why the team landed in its bucket.
- Records are sorted by `team_id`, and `summary` reports the bucket distribution, the rules and the feature list.
- `main()` writes `data/ai_recommendations.json` with `sort_keys=True`.
- The thresholds live in one `RULES` table, exported to `data/team_health_rules.json` with `sort_keys=True`, so the company simulator applies the same rules (SIM-COMPANY-013).

## HOW — Acceptance (= tests)
- AC-1: Given the sample teams, when `build_recommendations()` runs twice, then every team receives the same bucket in both runs.
- AC-2: Given the output records, when each `cluster` value is checked, then it is one of `thriving`, `steady` or `at_risk`.
- AC-3: Given the output payload, when the distribution is summed, then it equals `n_teams`.
- AC-4: Given any record, when its `recommended_actions` are compared to `CLUSTER_PLAYBOOK`, then they match the entry for that record bucket.
- AC-5: Given `data/team_health_rules.json` and each sample team's two metrics, when the thresholds are applied by hand, then every team receives the bucket `build_recommendations()` gave it, and the file equals `RULES`.

## WHERE — Current implementation
- `scripts/cluster_team_health.py`

## Notes & limitations
- The playbook text is static per bucket, so two teams in the same bucket receive identical advice regardless of which metric put them there.
- Decision (2026-12-13, owner): fixed thresholds replace KMeans. Measured on the base company and on simulated companies (4 scenarios, seeds 1-5, 50 and 200 people): KMeans on five metrics put 99-100% of burnout and high-turnover teams in `steady`, because comp ratio and performance (standard deviation 0.029 and 0.116 between teams) weighed as much as delivery; KMeans on delivery alone never produced `at_risk`. The thresholds give `at_risk` to 4-8% of healthy teams, 42-47% of burnout teams and 35% of high-turnover teams.
- The base company moved from 1 thriving / 6 steady / 1 at_risk to 2 / 2 / 4: Product Discovery (attainment 0.626), Revenue Ops (0.40) and Marketing & Brand (no project on track) joined Finance & Legal in `at_risk`, and Customer Success (1.011, all on track) became `thriving`.
- The thresholds 0.85 and 0.65 match the dashboard's team-bar colours; 0.85 is also the attainment a project needs to count as on track (`scripts/ingest_hr.py`).
