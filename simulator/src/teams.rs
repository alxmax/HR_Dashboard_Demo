// implements: SIM-COMPANY-013
//! Team-health bucket of a simulated team: the five metrics of
//! scripts/compute_team_metrics.py, standardized with the exported scaler, then
//! the nearest exported KMeans centroid. KMeans is never refit.

mod model {
    include!(concat!(env!("OUT_DIR"), "/cluster.rs"));
}
pub use model::CLUSTER_SHA256;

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

fn mean(v: &[f64]) -> f64 {
    v.iter().sum::<f64>() / v.len() as f64
}

pub struct ProjectStat {
    pub on_track: bool,
    pub completion_pct: f64,
    pub kpi_attainment: f64,
}

/// `[avg_perf_score, avg_kpi_attainment, on_track_pct, avg_completion_pct, avg_comp_ratio]`,
/// rounded as `build_kpis()` rounds them. A team always has at least one project.
pub fn metrics(perf: &[f64], comp_ratio: &[f64], projects: &[ProjectStat]) -> [f64; 5] {
    let on_track = projects.iter().filter(|p| p.on_track).count() as f64;
    [
        round_py(mean(perf), 2),
        round_py(mean(&projects.iter().map(|p| p.kpi_attainment).collect::<Vec<_>>()), 3),
        round_np(on_track / projects.len() as f64, 3),
        round_py(mean(&projects.iter().map(|p| p.completion_pct).collect::<Vec<_>>()), 1),
        round_py(mean(comp_ratio), 3),
    ]
}

/// Name of the nearest centroid; the first one wins a tie, as `np.argmin` does.
pub fn bucket(m: &[f64; 5]) -> &'static str {
    let z: [f64; 5] = core::array::from_fn(|i| (m[i] - model::CLUSTER_MEAN[i]) / model::CLUSTER_SCALE[i]);
    let mut best = (f64::INFINITY, 0);
    for (k, c) in model::CENTROIDS.iter().enumerate() {
        let d: f64 = (0..5).map(|i| (c[i] - z[i]) * (c[i] - z[i])).sum();
        if d < best.0 {
            best = (d, k);
        }
    }
    model::CLUSTER_NAMES[best.1]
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
    fn every_bucket_name_is_known() {
        for n in model::CLUSTER_NAMES {
            assert!(["thriving", "steady", "at_risk"].contains(&n));
        }
    }
}
