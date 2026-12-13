// implements: SIM-COMPANY-013
//! Generates a fictional company with the shape of sample_data/*.csv.
//!
//! The six model features are drawn around the reference company (the scaler
//! mean and scale exported with the attrition model), shifted by the scenario,
//! then clamped and rounded to the precision of the CSVs. Everything else
//! (names, roles, dates, projects) follows simple rules. The same scenario
//! shifts the same draws, so two scenarios with one seed are comparable.

use crate::date;
use crate::json::Json;
use crate::rng::Rng;
use crate::score;
use crate::teams;

pub const MIN_HEADCOUNT: u32 = 10;
pub const MAX_HEADCOUNT: u32 = 500;

pub struct Scenario {
    pub name: &'static str,
    /// Shift in reference standard deviations for tenure, comp ratio,
    /// performance, days since review, promotions and training hours.
    pub shift: [f64; 6],
    /// Mean KPI attainment of the company's projects.
    pub attainment: f64,
    /// Multiplier on hours worked.
    pub hours: f64,
}

pub const SCENARIOS: [Scenario; 4] = [
    Scenario { name: "reference", shift: [0.0; 6], attainment: 0.93, hours: 1.0 },
    Scenario { name: "healthy", shift: [0.6, 0.6, 0.6, -0.6, 0.6, 0.6], attainment: 1.0, hours: 0.98 },
    Scenario { name: "burnout", shift: [0.0, 0.0, -1.0, 1.5, 0.0, -1.5], attainment: 0.8, hours: 1.12 },
    Scenario { name: "high_turnover", shift: [-1.3, -1.2, 0.0, 0.8, -1.0, -1.0], attainment: 0.84, hours: 1.0 },
];

/// Lower and upper bound, and decimals, of each model feature as the CSV stores it.
const FEATURE_BOUNDS: [(f64, f64, usize); 6] =
    [(0.1, 30.0, 1), (0.6, 1.6, 2), (1.0, 5.0, 1), (0.0, 720.0, 0), (0.0, 6.0, 0), (0.0, 120.0, 0)];

struct Department {
    name: &'static str,
    roles: &'static [&'static str],
    lead: &'static str,
    midpoint_eur: f64,
    teams: &'static [&'static str],
}

const DEPARTMENTS: [Department; 6] = [
    Department {
        name: "Engineering",
        roles: &["Backend Engineer", "Frontend Engineer", "DevOps Engineer", "Data Engineer", "ML Engineer", "QA Engineer"],
        lead: "Engineering Manager",
        midpoint_eur: 70_000.0,
        teams: &["Platform", "Data Platform", "Mobile", "Payments", "Infrastructure", "Search"],
    },
    Department {
        name: "Product",
        roles: &["Product Manager", "Product Designer", "UX Researcher", "Product Analyst"],
        lead: "Head of Product",
        midpoint_eur: 65_000.0,
        teams: &["Product Discovery", "Growth", "Design Systems"],
    },
    Department {
        name: "Operations",
        roles: &["Customer Success Manager", "Onboarding Specialist", "Support Engineer", "RevOps Analyst"],
        lead: "Operations Lead",
        midpoint_eur: 50_000.0,
        teams: &["Customer Success", "Revenue Operations", "Support"],
    },
    Department {
        name: "HR",
        roles: &["HR Business Partner", "Recruiter", "People Ops Specialist"],
        lead: "HR Lead",
        midpoint_eur: 50_000.0,
        teams: &["People & Culture", "Talent"],
    },
    Department {
        name: "Finance",
        roles: &["Accountant", "Finance Analyst", "Legal Counsel"],
        lead: "Head of Finance",
        midpoint_eur: 62_000.0,
        teams: &["Finance & Legal", "Controlling"],
    },
    Department {
        name: "Marketing",
        roles: &["Marketing Manager", "Content Strategist", "Brand Designer", "Marketing Analyst"],
        lead: "Marketing Lead",
        midpoint_eur: 55_000.0,
        teams: &["Marketing & Brand", "Content"],
    },
];

/// Department of the n-th team, mirroring the reference company's mix.
const DEPARTMENT_CYCLE: [usize; 8] = [0, 0, 1, 2, 2, 3, 4, 5];

const FIRST_NAMES: [&str; 30] = [
    "Ana", "Irina", "Teodora", "Sorina", "Corina", "Delia", "Emilia", "Flavia", "Georgiana", "Lavinia",
    "Monica", "Patricia", "Renata", "Silvia", "Victoria", "Alexandru", "Bogdan", "Ciprian", "Dorin", "Eugen",
    "Horia", "Ionut", "Laurentiu", "Matei", "Nicolae", "Ovidiu", "Petru", "Robert", "Silviu", "Valentin",
];
/// No last name here appears in sample_data/employees.csv, so no generated
/// full name can equal a reference employee's.
const LAST_NAMES: [&str; 30] = [
    "Moldovan", "Nistor", "Rusu", "Zamfir", "Ghita", "Bucur", "Preda", "Matei", "Nedelcu", "Oprea",
    "Paraschiv", "Rotaru", "Serban", "Tudose", "Vasilescu", "Zaharia", "Bejan", "Chirila", "Dinu", "Florea",
    "Gheorghe", "Husar", "Ilie", "Jitaru", "Lungu", "Mocanu", "Nae", "Pana", "Roman", "Suciu",
];
const LOCATIONS: [&str; 4] = ["Bucharest", "Cluj", "Iasi", "Remote"];
const PROJECTS: [&str; 10] = [
    "Platform Migration", "Reporting Revamp", "Onboarding Flow", "Cost Review", "Quality Program",
    "Automation Pilot", "Data Cleanup", "Customer Portal", "Compliance Audit", "Hiring Drive",
];
const KPI_METRICS: [&str; 6] =
    ["coverage_pct", "activation_rate", "renewal_rate", "plan_accuracy", "findings_closed", "tickets_resolved"];
const KPI_TARGETS: [f64; 5] = [50.0, 100.0, 200.0, 500.0, 1000.0];
const PRIORITIES: [&str; 4] = ["high", "medium", "medium", "low"];

pub struct Employee {
    pub emp_id: String,
    pub full_name: String,
    pub role: String,
    pub team: usize,
    /// The six model features, as stored: tenure, comp ratio, performance,
    /// days since review, promotions, training hours.
    pub features: [f64; 6],
    pub annual_comp_eur: i64,
    pub hire_day: i64,
    pub review_day: i64,
    pub hours_worked_ytd: i64,
    pub medical: i64,
    pub safety: i64,
    pub first_aid: Option<i64>,
    pub mgmt_training: Option<i64>,
}

pub struct Project {
    pub project_id: String,
    pub project_name: String,
    pub team: usize,
    pub owner: usize,
    pub status: &'static str,
    pub completion_pct: i64,
    pub start_day: i64,
    pub due_day: i64,
    pub kpi_metric: &'static str,
    pub kpi_target: f64,
    pub kpi_actual: f64,
    pub priority: &'static str,
}

pub struct Team {
    pub team_id: String,
    pub team_name: String,
    pub department: usize,
    pub location: &'static str,
    pub lead: usize,
    pub cluster: &'static str,
}

pub struct Company {
    pub scenario: &'static Scenario,
    pub seed: u32,
    pub employees: Vec<Employee>,
    pub teams: Vec<Team>,
    pub projects: Vec<Project>,
}

pub fn scenario(name: &str) -> Option<&'static Scenario> {
    SCENARIOS.iter().find(|s| s.name == name)
}

pub fn generate(scenario: &'static Scenario, seed: u32, headcount: u32) -> Result<Company, String> {
    if !(MIN_HEADCOUNT..=MAX_HEADCOUNT).contains(&headcount) {
        return Err(format!("headcount must be {MIN_HEADCOUNT} to {MAX_HEADCOUNT}, got {headcount}"));
    }
    let mut rng = Rng::new(u64::from(seed));
    let today = date::as_of();
    let n = headcount as usize;
    let n_teams = ((n * 4 + 12) / 25).clamp(2, 80); // round(n / 6.25)

    let mut teams = Vec::with_capacity(n_teams);
    let mut per_department = [0usize; 6];
    for t in 0..n_teams {
        let d = DEPARTMENT_CYCLE[t % DEPARTMENT_CYCLE.len()];
        let k = per_department[d];
        per_department[d] += 1;
        let names = DEPARTMENTS[d].teams;
        let mut name = names[k % names.len()].to_string();
        if k >= names.len() {
            name = format!("{name} {}", k / names.len() + 1);
        }
        teams.push(Team {
            team_id: format!("ST{:02}", t + 1),
            team_name: name,
            department: d,
            location: rng.pick(&LOCATIONS),
            lead: t, // employee t is the first member of team t
            cluster: "",
        });
    }

    let mut employees = Vec::with_capacity(n);
    for i in 0..n {
        let team = i % n_teams;
        let dept = &DEPARTMENTS[teams[team].department];
        let is_lead = i < n_teams;
        let features: [f64; 6] = core::array::from_fn(|j| {
            let z = rng.normal() + scenario.shift[j];
            let (lo, hi, dp) = FEATURE_BOUNDS[j];
            teams::round_py((score::reference_mean(j) + z * score::reference_scale(j)).clamp(lo, hi), dp)
        });
        let [tenure, comp_ratio, perf, days, _, _] = features;
        let (role, level) = if is_lead {
            (dept.lead.to_string(), 1.5)
        } else {
            let base = *rng.pick(dept.roles);
            if tenure >= 5.0 && perf >= 4.2 {
                (format!("Senior {base}"), 1.25)
            } else if tenure < 1.0 {
                (format!("Junior {base}"), 0.75)
            } else {
                (base.to_string(), 1.0)
            }
        };
        let full_name = format!("{} {}", rng.pick(&FIRST_NAMES), rng.pick(&LAST_NAMES));
        let hours = (697.0 + 20.0 * rng.normal()) * scenario.hours;
        let has_first_aid = rng.uniform() < 0.75;
        employees.push(Employee {
            emp_id: format!("S{:04}", i + 1),
            full_name,
            role,
            team,
            features,
            annual_comp_eur: (dept.midpoint_eur * level * comp_ratio / 1000.0).round_ties_even() as i64 * 1000,
            hire_day: today - (tenure * 365.25).round_ties_even() as i64,
            review_day: today - days as i64,
            hours_worked_ytd: hours.round_ties_even() as i64,
            medical: today + rng.int(-45, 240),
            safety: today + rng.int(-60, 220),
            first_aid: if has_first_aid { Some(today + rng.int(120, 380)) } else { None },
            mgmt_training: if is_lead { Some(today + rng.int(30, 140)) } else { None },
        });
    }

    let mut projects = Vec::new();
    for t in 0..n_teams {
        let members: Vec<usize> = (t..n).step_by(n_teams).collect();
        for _ in 0..rng.int(1, 3) {
            let attainment = (scenario.attainment + 0.12 * rng.normal()).clamp(0.3, 1.4);
            let target = *rng.pick(&KPI_TARGETS);
            let completed = rng.uniform() < 0.2;
            let completion = if completed {
                100
            } else {
                (55.0 + 20.0 * rng.normal() + (attainment - 0.9) * 50.0).round_ties_even().clamp(0.0, 99.0) as i64
            };
            let status = if completion == 100 {
                "completed"
            } else if attainment < 0.75 {
                "at_risk"
            } else if completion < 10 {
                "planned"
            } else {
                "in_progress"
            };
            let start_day = today - rng.int(30, 240);
            projects.push(Project {
                project_id: format!("SP{:03}", projects.len() + 1),
                project_name: rng.pick(&PROJECTS).to_string(),
                team: t,
                owner: *rng.pick(&members),
                status,
                completion_pct: completion,
                start_day,
                due_day: start_day + rng.int(90, 300),
                kpi_metric: rng.pick(&KPI_METRICS),
                kpi_target: target,
                kpi_actual: teams::round_py(target * attainment, 2),
                priority: rng.pick(&PRIORITIES),
            });
        }
    }

    for (t, team) in teams.iter_mut().enumerate() {
        let members = employees.iter().filter(|e| e.team == t);
        let perf: Vec<f64> = members.clone().map(|e| e.features[2]).collect();
        let comp: Vec<f64> = members.map(|e| e.features[1]).collect();
        let stats: Vec<teams::ProjectStat> = projects
            .iter()
            .filter(|p| p.team == t)
            .map(|p| {
                let a = p.kpi_actual / p.kpi_target;
                teams::ProjectStat {
                    // scripts/ingest_hr.py: in progress or completed, and attainment >= 0.85
                    on_track: matches!(p.status, "in_progress" | "completed") && a >= 0.85,
                    completion_pct: p.completion_pct as f64,
                    kpi_attainment: a,
                }
            })
            .collect();
        team.cluster = teams::bucket(&teams::metrics(&perf, &comp, &stats));
    }

    Ok(Company { scenario, seed, employees, teams, projects })
}

fn opt_date(d: Option<i64>) -> Json {
    d.map_or(Json::Null, |d| Json::Str(date::iso(d)))
}

impl Company {
    /// The company as JSON with sorted keys; column names follow sample_data/*.csv.
    pub fn to_json(&self) -> String {
        let s = |v: &str| Json::Str(v.to_string());
        let employees = self.employees.iter().map(|e| {
            let f = e.features;
            Json::Obj(vec![
                ("emp_id", s(&e.emp_id)),
                ("full_name", s(&e.full_name)),
                ("role", s(&e.role)),
                ("team_id", s(&self.teams[e.team].team_id)),
                ("hire_date", s(&date::iso(e.hire_day))),
                ("tenure_years", Json::Num(f[0])),
                ("annual_comp_eur", Json::Int(e.annual_comp_eur)),
                ("comp_ratio", Json::Num(f[1])),
                ("perf_score", Json::Num(f[2])),
                ("last_review_date", s(&date::iso(e.review_day))),
                ("promotions_count", Json::Int(f[4] as i64)),
                ("training_hours_ytd", Json::Int(f[5] as i64)),
                ("hours_worked_ytd", Json::Int(e.hours_worked_ytd)),
                ("medical_check_expiry", s(&date::iso(e.medical))),
                ("safety_training_expiry", s(&date::iso(e.safety))),
                ("first_aid_cert_expiry", opt_date(e.first_aid)),
                ("mgmt_training_expiry", opt_date(e.mgmt_training)),
            ])
        });
        let teams = self.teams.iter().enumerate().map(|(t, team)| {
            let members = self.employees.iter().filter(|e| e.team == t);
            Json::Obj(vec![
                ("team_id", s(&team.team_id)),
                ("team_name", s(&team.team_name)),
                ("department", s(DEPARTMENTS[team.department].name)),
                ("lead_emp_id", s(&self.employees[team.lead].emp_id)),
                ("headcount", Json::Int(members.clone().count() as i64)),
                ("annual_budget_eur", Json::Int(members.map(|e| e.annual_comp_eur).sum::<i64>() * 16 / 10)),
                ("location", s(team.location)),
                ("cluster", s(team.cluster)),
            ])
        });
        let projects = self.projects.iter().map(|p| {
            Json::Obj(vec![
                ("project_id", s(&p.project_id)),
                ("project_name", s(&p.project_name)),
                ("team_id", s(&self.teams[p.team].team_id)),
                ("owner_emp_id", s(&self.employees[p.owner].emp_id)),
                ("status", s(p.status)),
                ("completion_pct", Json::Int(p.completion_pct)),
                ("start_date", s(&date::iso(p.start_day))),
                ("due_date", s(&date::iso(p.due_day))),
                ("kpi_metric", s(p.kpi_metric)),
                ("kpi_target", Json::Num(p.kpi_target)),
                ("kpi_actual", Json::Num(p.kpi_actual)),
                ("priority", s(p.priority)),
            ])
        });
        let mut out = String::new();
        Json::Obj(vec![
            ("as_of", s(&date::iso(date::as_of()))),
            ("scenario", s(self.scenario.name)),
            ("seed", Json::Int(i64::from(self.seed))),
            ("headcount", Json::Int(self.employees.len() as i64)),
            ("employees", Json::Arr(employees.collect())),
            ("teams", Json::Arr(teams.collect())),
            ("projects", Json::Arr(projects.collect())),
        ])
        .write(&mut out);
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn risks(name: &str, seed: u32) -> Vec<f64> {
        let c = generate(scenario(name).unwrap(), seed, 50).unwrap();
        c.employees.iter().map(|e| score::adverse_risk(&e.features)).collect()
    }
    fn n_high(r: &[f64]) -> usize {
        r.iter().filter(|&&x| score::label(x) == "high").count()
    }
    fn mean_sd(v: &[f64]) -> (f64, f64) {
        let m = v.iter().sum::<f64>() / v.len() as f64;
        (m, (v.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / (v.len() - 1) as f64).sqrt())
    }

    /// AC-1: the scenarios tell the story their names promise, in every seed.
    /// The model weights tenure, pay and promotions weakly, so high_turnover is
    /// judged on mean risk against the reference scenario with the same seed.
    #[test]
    fn scenario_risk_bands() {
        let mut failures = Vec::new();
        let mut seed_means = std::collections::BTreeMap::<&str, Vec<f64>>::new();
        for name in ["reference", "healthy", "burnout", "high_turnover"] {
            for seed in 1..=5 {
                let r = risks(name, seed);
                let (h, m) = (n_high(&r), mean_sd(&r).0);
                eprintln!("{name:14} seed {seed}: high {h:2}/50 mean {m:.3}");
                if (name == "healthy" && h > 4) || (name == "burnout" && h <= 4) {
                    failures.push(format!("{name} seed {seed}: {h} high"));
                }
                seed_means.entry(name).or_default().push(m);
            }
        }
        for (seed, (t, r)) in seed_means["high_turnover"].iter().zip(&seed_means["reference"]).enumerate() {
            if t - r < 0.08 {
                failures.push(format!("high_turnover seed {}: mean {t:.3} vs reference {r:.3}", seed + 1));
            }
        }
        let (h, b) = (mean_sd(&seed_means["healthy"]), mean_sd(&seed_means["burnout"]));
        eprintln!("healthy {h:?} burnout {b:?}");
        if b.0 - h.0 <= 2.0 * h.1.max(b.1) {
            failures.push(format!("burnout-healthy gap {:.3} vs SD {:.3}", b.0 - h.0, h.1.max(b.1)));
        }
        assert!(failures.is_empty(), "{failures:?}");
    }

    /// AC-3
    #[test]
    fn headcount_bounds() {
        let s = scenario("reference").unwrap();
        assert!(generate(s, 1, 9).is_err() && generate(s, 1, 501).is_err());
        assert_eq!(generate(s, 1, 10).unwrap().employees.len(), 10);
        let big = generate(s, 1, 500).unwrap();
        assert_eq!((big.employees.len(), big.teams.len()), (500, 80));
    }

    /// AC-4
    #[test]
    fn ids_cannot_collide_with_real_ones() {
        let c = generate(scenario("burnout").unwrap(), 3, 120).unwrap();
        for e in &c.employees {
            assert!(e.emp_id.len() == 5 && e.emp_id.starts_with('S') && e.emp_id[1..].bytes().all(|b| b.is_ascii_digit()));
        }
        for t in &c.teams {
            assert!(t.team_id.len() == 4 && t.team_id.starts_with("ST") && t.team_id[2..].bytes().all(|b| b.is_ascii_digit()));
        }
    }

    #[test]
    fn same_inputs_same_json_and_every_team_has_a_project() {
        let s = scenario("high_turnover").unwrap();
        let c = generate(s, 42, 77).unwrap();
        assert_eq!(c.to_json(), generate(s, 42, 77).unwrap().to_json());
        assert!((0..c.teams.len()).all(|t| c.projects.iter().any(|p| p.team == t)));
    }
}
