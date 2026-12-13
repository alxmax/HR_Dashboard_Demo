// implements: SIM-COMPANY-013
//! Team-health bucket of a simulated team: two metrics of
//! scripts/compute_team_metrics.py, rounded as it rounds them, then the rules
//! scripts/cluster_team_health.py exports to data/team_health_rules.json.

mod model {
    include!(concat!(env!("OUT_DIR"), "/team_rules.rs"));
}
pub use model::RULES_SHA256;

/// Python's `round(x, ndigits)`: round half to even on the exact binary value.
/// Rust's fixed-precision formatting rounds the same way.
pub fn round_py(x: f64, ndigits: usize) -> f64 {
    format!("{x:.ndigits$}").parse().unwrap()
}

/// pandas/numpy `Series.round(n)`: scale, round half to even, scale back.
fn round_np(x: f64, ndigits: i32) -> f64 {
    let p = 10f64.powi(ndigits);
    (x * p).round_ties_even() / p
}

pub struct ProjectStat {
    pub on_track: bool,
    pub kpi_attainment: f64,
}

/// `[avg_kpi_attainment, on_track_pct]`, rounded as `build_kpis()` rounds them.
/// A team always has at least one project.
pub fn metrics(projects: &[ProjectStat]) -> [f64; 2] {
    let n = projects.len() as f64;
    let attainment = projects.iter().map(|p| p.kpi_attainment).sum::<f64>() / n;
    let on_track = projects.iter().filter(|p| p.on_track).count() as f64;
    [round_py(attainment, 3), round_np(on_track / n, 3)]
}

/// The bucket `team_bucket()` in scripts/cluster_team_health.py gives.
pub fn bucket(m: &[f64; 2]) -> &'static str {
    let [attainment, on_track] = *m;
    if attainment >= model::THRIVING_MIN_ATTAINMENT && on_track >= model::THRIVING_MIN_ON_TRACK {
        "thriving"
    } else if attainment < model::AT_RISK_BELOW_ATTAINMENT || on_track <= model::AT_RISK_MAX_ON_TRACK {
        "at_risk"
    } else {
        "steady"
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rounding_matches_python_and_numpy() {
        // Python: round(0.125, 2) == 0.12, round(2.675, 2) == 2.67, round(0.5, 0) == 0.0
        assert_eq!(round_py(0.125, 2), 0.12);
        assert_eq!(round_py(2.675, 2), 2.67);
        assert_eq!(round_py(0.5, 0), 0.0);
        // numpy: np.round(1/3, 3) == 0.333, np.round(0.0625, 3) == 0.062
        assert_eq!(round_np(1.0 / 3.0, 3), 0.333);
        assert_eq!(round_np(0.0625, 3), 0.062);
    }

    #[test]
    fn rules_put_edge_cases_in_the_expected_bucket() {
        assert_eq!(bucket(&[0.85, 0.5]), "thriving");
        assert_eq!(bucket(&[0.849, 1.0]), "steady");
        assert_eq!(bucket(&[0.9, 0.0]), "at_risk");
        assert_eq!(bucket(&[0.649, 0.5]), "at_risk");
        assert_eq!(bucket(&[0.65, 0.333]), "steady");
    }
}
