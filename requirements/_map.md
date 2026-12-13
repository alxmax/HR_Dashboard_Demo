---
generated: 2026-12-13
engine: 2026-12-04.1
nodes: 17
edges: 18
design pass-rate: 69% (22/32 source files without a design candidate)
---

# Requirement Map

## System Map

_Capabilities grouped by area; thick border = bus; arrows = `depends_on`. Edges into the bus/hubs are hidden (the Dependency Map shows area-level coupling)._

```mermaid
graph LR
  subgraph sg_API["API"]
    API_READ_SCORE_010["Read endpoints and live attrition scoring<br><small>API-READ-SCORE-010</small>"]
    API_TIME_OFF_011["Leave requests: public write endpoint with validation and abuse limits<br><small>API-TIME-OFF-011</small>"]
  end
  subgraph sg_PIPE["PIPE"]
    PIPE_ATTRITION_003["Retention-risk scoring - IsolationForest anomaly score per employee<br><small>PIPE-ATTRITION-003</small>"]
    PIPE_CALENDAR_007["Calendar sync - fourteen-day window of HR-relevant events<br><small>PIPE-CALENDAR-007</small>"]
    PIPE_CLUSTER_004["Team-health clustering - three buckets with a recommended next action<br><small>PIPE-CLUSTER-004</small>"]
    PIPE_COMPLIANCE_005["Certification compliance and overtime exposure<br><small>PIPE-COMPLIANCE-005</small>"]
    PIPE_EMAIL_INTAKE_006["Email intake - inbox messages parsed into time-off rows<br><small>PIPE-EMAIL-INTAKE-006</small>"]
    PIPE_INGEST_HR_001["HR CSV ingest - normalized employee, team and project tables<br><small>PIPE-INGEST-HR-001</small>"]
    PIPE_ORCHESTRATOR_008["Pipeline orchestrator - one command, every artifact, byte-identical on re-run<br><small>PIPE-ORCHESTRATOR-008</small>"]
    PIPE_TEAM_METRICS_002["Team KPI rollup - per-team and org-wide people metrics<br><small>PIPE-TEAM-METRICS-002</small>"]
  end
  subgraph sg_SIM["SIM"]
    SIM_COMPANY_013["Company simulator - generate a fictional company from a scenario and a seed<br><small>SIM-COMPANY-013</small>"]
    SIM_DASHBOARD_015["Simulator in the dashboard - one data path, isolated from the live API<br><small>SIM-DASHBOARD-015</small>"]
    SIM_SCORE_014["Simulator risk score - the attrition model ported to Rust, adverse deviations only<br><small>SIM-SCORE-014</small>"]
  end
  subgraph sg_misc["misc"]
    ARCH_API_001["Backend API: read, score and store leave requests<br><small>ARCH-API-001</small>"]
    DB_TIME_OFF_STORE_012["Leave-request table and its idempotent migration<br><small>DB-TIME-OFF-STORE-012</small>"]
    MCP_SERVER_009["MCP server stub - pipeline artifacts exposed to an LLM client<br><small>MCP-SERVER-009</small>"]
    SYS_HR_INSIGHT_001["HR sees who needs attention and who is away, in one place<br><small>SYS-HR-INSIGHT-001</small>"]
  end
  API_READ_SCORE_010 --> PIPE_ATTRITION_003
  MCP_SERVER_009 --> PIPE_ORCHESTRATOR_008
  PIPE_ORCHESTRATOR_008 --> PIPE_ATTRITION_003
  PIPE_ORCHESTRATOR_008 --> PIPE_CLUSTER_004
  PIPE_ORCHESTRATOR_008 --> PIPE_COMPLIANCE_005
  PIPE_ORCHESTRATOR_008 --> PIPE_EMAIL_INTAKE_006
  PIPE_ORCHESTRATOR_008 --> PIPE_CALENDAR_007
  SIM_COMPANY_013 --> SIM_SCORE_014
  SIM_COMPANY_013 --> PIPE_CLUSTER_004
  SIM_DASHBOARD_015 --> SIM_COMPANY_013
  SIM_SCORE_014 --> PIPE_ATTRITION_003
  style DB_TIME_OFF_STORE_012 stroke-width:3px
  style PIPE_INGEST_HR_001 stroke-width:3px
  style PIPE_TEAM_METRICS_002 stroke-width:3px
```

## Requirement-to-Code

_Each system/architecture requirement → its code; arrow label = role (`implements` / `tested-by`). Red = confirmed but no code linked (a gap); grey = baseline/draft, not linked yet (expected). Code-level requirements are omitted here (see the viewer)._

```mermaid
graph LR
  ARCH_API_001["Backend API: read, score and store leave requests<br><small>ARCH-API-001</small>"]
  f_api_index_py_1["api/index.py:1"]
  ARCH_API_001 -->|implements| f_api_index_py_1
  f_tests_test_api_py_1["tests/test_api.py:1"]
  ARCH_API_001 -->|tested-by| f_tests_test_api_py_1
  f_tests_test_time_off_py_1["tests/test_time_off.py:1"]
  ARCH_API_001 -->|tested-by| f_tests_test_time_off_py_1
  MCP_SERVER_009["MCP server stub - pipeline artifacts exposed to an LLM client<br><small>MCP-SERVER-009</small>"]
  f_scripts_mcp_server_py_18["scripts/mcp_server.py:18"]
  MCP_SERVER_009 -->|implements| f_scripts_mcp_server_py_18
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  MCP_SERVER_009 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_ATTRITION_003["Retention-risk scoring - IsolationForest anomaly score per employee<br><small>PIPE-ATTRITION-003</small>"]
  f_scripts_attrition_model_py_12["scripts/attrition_model.py:12"]
  PIPE_ATTRITION_003 -->|implements| f_scripts_attrition_model_py_12
  f_scripts_score_attrition_risk_py_10["scripts/score_attrition_risk.py:10"]
  PIPE_ATTRITION_003 -->|implements| f_scripts_score_attrition_risk_py_10
  f_tests_test_api_py_1["tests/test_api.py:1"]
  PIPE_ATTRITION_003 -->|tested-by| f_tests_test_api_py_1
  f_tests_test_rust_parity_py_7["tests/test_rust_parity.py:7"]
  PIPE_ATTRITION_003 -->|tested-by| f_tests_test_rust_parity_py_7
  PIPE_CALENDAR_007["Calendar sync - fourteen-day window of HR-relevant events<br><small>PIPE-CALENDAR-007</small>"]
  f_scripts_sync_calendar_py_17["scripts/sync_calendar.py:17"]
  PIPE_CALENDAR_007 -->|implements| f_scripts_sync_calendar_py_17
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_CALENDAR_007 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_CLUSTER_004["Team-health clustering - three buckets with a recommended next action<br><small>PIPE-CLUSTER-004</small>"]
  f_scripts_cluster_team_health_py_7["scripts/cluster_team_health.py:7"]
  PIPE_CLUSTER_004 -->|implements| f_scripts_cluster_team_health_py_7
  f_tests_test_company_generator_py_8["tests/test_company_generator.py:8"]
  PIPE_CLUSTER_004 -->|tested-by| f_tests_test_company_generator_py_8
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_CLUSTER_004 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_COMPLIANCE_005["Certification compliance and overtime exposure<br><small>PIPE-COMPLIANCE-005</small>"]
  f_scripts_check_compliance_py_16["scripts/check_compliance.py:16"]
  PIPE_COMPLIANCE_005 -->|implements| f_scripts_check_compliance_py_16
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_COMPLIANCE_005 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_EMAIL_INTAKE_006["Email intake - inbox messages parsed into time-off rows<br><small>PIPE-EMAIL-INTAKE-006</small>"]
  f_scripts_ingest_emails_py_19["scripts/ingest_emails.py:19"]
  PIPE_EMAIL_INTAKE_006 -->|implements| f_scripts_ingest_emails_py_19
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_EMAIL_INTAKE_006 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_INGEST_HR_001["HR CSV ingest - normalized employee, team and project tables<br><small>PIPE-INGEST-HR-001</small>"]
  f_scripts_ingest_hr_py_7["scripts/ingest_hr.py:7"]
  PIPE_INGEST_HR_001 -->|implements| f_scripts_ingest_hr_py_7
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_INGEST_HR_001 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_ORCHESTRATOR_008["Pipeline orchestrator - one command, every artifact, byte-identical on re-run<br><small>PIPE-ORCHESTRATOR-008</small>"]
  f_scripts_build_people_analytics_py_18["scripts/build_people_analytics.py:18"]
  PIPE_ORCHESTRATOR_008 -->|implements| f_scripts_build_people_analytics_py_18
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_ORCHESTRATOR_008 -->|tested-by| f_tests_test_pipeline_py_1
  PIPE_TEAM_METRICS_002["Team KPI rollup - per-team and org-wide people metrics<br><small>PIPE-TEAM-METRICS-002</small>"]
  f_scripts_compute_team_metrics_py_2["scripts/compute_team_metrics.py:2"]
  PIPE_TEAM_METRICS_002 -->|implements| f_scripts_compute_team_metrics_py_2
  f_tests_test_pipeline_py_1["tests/test_pipeline.py:1"]
  PIPE_TEAM_METRICS_002 -->|tested-by| f_tests_test_pipeline_py_1
  SIM_COMPANY_013["Company simulator - generate a fictional company from a scenario and a seed<br><small>SIM-COMPANY-013</small>"]
  f_docs_architecture_overview_html_4["docs/architecture-overview.html:4"]
  SIM_COMPANY_013 -->|generated-from| f_docs_architecture_overview_html_4
  f_simulator_build_rs_1["simulator/build.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_build_rs_1
  f_simulator_src_company_rs_1["simulator/src/company.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_company_rs_1
  f_simulator_src_date_rs_1["simulator/src/date.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_date_rs_1
  f_simulator_src_json_rs_1["simulator/src/json.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_json_rs_1
  f_simulator_src_lib_rs_1["simulator/src/lib.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_lib_rs_1
  f_simulator_src_rng_rs_1["simulator/src/rng.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_rng_rs_1
  f_simulator_src_teams_rs_1["simulator/src/teams.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_teams_rs_1
  f_simulator_src_bin_generate_rs_1["simulator/src/bin/generate.rs:1"]
  SIM_COMPANY_013 -->|implements| f_simulator_src_bin_generate_rs_1
  f_tests_test_company_generator_py_8["tests/test_company_generator.py:8"]
  SIM_COMPANY_013 -->|tested-by| f_tests_test_company_generator_py_8
  SIM_DASHBOARD_015["Simulator in the dashboard - one data path, isolated from the live API<br><small>SIM-DASHBOARD-015</small>"]
  f_dashboard_demo_html_968["dashboard_demo.html:968"]
  SIM_DASHBOARD_015 -->|implements| f_dashboard_demo_html_968
  f_docs_architecture_overview_html_4["docs/architecture-overview.html:4"]
  SIM_DASHBOARD_015 -->|generated-from| f_docs_architecture_overview_html_4
  f_scripts_embed_wasm_py_10["scripts/embed_wasm.py:10"]
  SIM_DASHBOARD_015 -->|implements| f_scripts_embed_wasm_py_10
  f_simulator_src_lib_rs_1["simulator/src/lib.rs:1"]
  SIM_DASHBOARD_015 -->|implements| f_simulator_src_lib_rs_1
  f_tests_test_simulator_dashboard_py_13["tests/test_simulator_dashboard.py:13"]
  SIM_DASHBOARD_015 -->|tested-by| f_tests_test_simulator_dashboard_py_13
  SIM_SCORE_014["Simulator risk score - the attrition model ported to Rust, adverse deviations only<br><small>SIM-SCORE-014</small>"]
  f_simulator_build_rs_1["simulator/build.rs:1"]
  SIM_SCORE_014 -->|implements| f_simulator_build_rs_1
  f_simulator_src_lib_rs_1["simulator/src/lib.rs:1"]
  SIM_SCORE_014 -->|implements| f_simulator_src_lib_rs_1
  f_simulator_src_score_rs_1["simulator/src/score.rs:1"]
  SIM_SCORE_014 -->|implements| f_simulator_src_score_rs_1
  f_simulator_src_bin_score_rs_1["simulator/src/bin/score.rs:1"]
  SIM_SCORE_014 -->|implements| f_simulator_src_bin_score_rs_1
  f_tests_test_company_generator_py_8["tests/test_company_generator.py:8"]
  SIM_SCORE_014 -->|tested-by| f_tests_test_company_generator_py_8
  f_tests_test_rust_parity_py_7["tests/test_rust_parity.py:7"]
  SIM_SCORE_014 -->|tested-by| f_tests_test_rust_parity_py_7
  SYS_HR_INSIGHT_001["HR sees who needs attention and who is away, in one place<br><small>SYS-HR-INSIGHT-001</small>"]
  f_docs_architecture_overview_html_4["docs/architecture-overview.html:4"]
  SYS_HR_INSIGHT_001 -->|generated-from| f_docs_architecture_overview_html_4
```

## Dependency Map

_Area-level coupling: one box per area (N caps), arrow A->B = some capability in A depends on one in B. The System Map has the per-capability detail._

```mermaid
graph LR
  a_API["API<br><small>2 caps</small>"]
  a_PIPE["PIPE<br><small>8 caps</small>"]
  a_SIM["SIM<br><small>3 caps</small>"]
  a_misc["misc<br><small>4 caps</small>"]
  a_API --> a_PIPE
  a_API --> a_misc
  a_SIM --> a_PIPE
  a_misc --> a_PIPE
  style a_PIPE stroke-width:3px
  style a_misc stroke-width:3px
```

## Risk & Unknowns

_Requirements needing attention: red = unimplemented (confirmed, no code); orange = unreviewed (promote after review); yellow = untested (implemented but no tested-by — set `test_exempt` to silence), or unverified-intent (open verify-intent question)._

```mermaid
graph LR
  ok["No risk signals detected"]
```
