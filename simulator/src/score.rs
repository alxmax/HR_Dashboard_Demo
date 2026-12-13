// implements: SIM-SCORE-014
//! Rust port of `scripts/attrition_model.py`: scores rows against the exported
//! IsolationForest. Raw scores match the numpy scorer within 1e-9.

mod model {
    include!(concat!(env!("OUT_DIR"), "/model.rs"));
}
pub use model::MODEL_SHA256;

const EULER_GAMMA: f64 = 0.577_215_664_901_532_9;

/// +1 where a higher value is the adverse direction, -1 where a lower one is.
/// Order: tenure, comp ratio, performance, days since review, promotions, training hours.
pub const ADVERSE_SIGN: [f64; 6] = [-1.0, -1.0, -1.0, 1.0, -1.0, -1.0];

fn average_path_length(n: usize) -> f64 {
    match n {
        0 | 1 => 0.0,
        2 => 1.0,
        _ => {
            let n = n as f64;
            2.0 * ((n - 1.0).ln() + EULER_GAMMA) - 2.0 * (n - 1.0) / n
        }
    }
}

/// Mean of feature `i` in the reference company (the exported scaler).
pub fn reference_mean(i: usize) -> f64 {
    model::SCALER_MEAN[i]
}

/// Standard deviation of feature `i` in the reference company.
pub fn reference_scale(i: usize) -> f64 {
    model::SCALER_SCALE[i]
}

pub fn standardize(x: &[f64; 6]) -> [f64; 6] {
    core::array::from_fn(|i| (x[i] - model::SCALER_MEAN[i]) / model::SCALER_SCALE[i])
}

/// Anomaly score of one standardized row, equal to `-IsolationForest.score_samples`.
pub fn raw_score(z: &[f64; 6]) -> f64 {
    // sklearn trees compare float32 inputs against float64 thresholds
    let z32: [f64; 6] = core::array::from_fn(|i| z[i] as f32 as f64);
    let mut depth = 0.0;
    for t in 0..model::TREE_START.len() - 1 {
        let mut node = model::TREE_START[t];
        while model::LEFT[node] != -1 {
            let f = model::FEATURE[node] as usize;
            node = if z32[f] <= model::THRESHOLD[node] { model::LEFT[node] } else { model::RIGHT[node] } as usize;
        }
        depth += model::LEAF_PATH[node];
    }
    let n_trees = (model::TREE_START.len() - 1) as f64;
    2f64.powf(-depth / (n_trees * average_path_length(model::MAX_SAMPLES)))
}

/// Maps a raw score onto 0..1 against the reference company's min and max.
pub fn normalize(raw: f64) -> f64 {
    if model::RAW_MAX <= model::RAW_MIN {
        return 0.0;
    }
    ((raw - model::RAW_MIN) / (model::RAW_MAX - model::RAW_MIN)).clamp(0.0, 1.0)
}

pub fn label(score: f64) -> &'static str {
    if score >= 0.66 {
        "high"
    } else if score >= 0.40 {
        "medium"
    } else {
        "low"
    }
}

/// Sets every favourable deviation to 0, the reference mean, so only adverse ones count.
pub fn adverse_only(z: &[f64; 6]) -> [f64; 6] {
    core::array::from_fn(|i| if z[i] * ADVERSE_SIGN[i] > 0.0 { z[i] } else { 0.0 })
}

/// Risk of a simulated employee from raw features: adverse deviations only,
/// normalized against the reference company.
pub fn adverse_risk(x: &[f64; 6]) -> f64 {
    normalize(raw_score(&adverse_only(&standardize(x))))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn labels_follow_the_pipeline_thresholds() {
        assert_eq!(label(0.66), "high");
        assert_eq!(label(0.659), "medium");
        assert_eq!(label(0.40), "medium");
        assert_eq!(label(0.399), "low");
    }

    #[test]
    fn adverse_only_keeps_adverse_deviations() {
        let z = [-1.0, 1.0, -2.0, 2.0, 0.5, -0.5];
        assert_eq!(adverse_only(&z), [-1.0, 0.0, -2.0, 2.0, 0.0, -0.5]);
    }

    #[test]
    fn better_company_reads_low_and_worse_reads_high() {
        let better: [f64; 6] = core::array::from_fn(|i| -2.0 * ADVERSE_SIGN[i]);
        let worse: [f64; 6] = core::array::from_fn(|i| 2.0 * ADVERSE_SIGN[i]);
        assert!(normalize(raw_score(&better)) > 0.9, "two-sided flags the better row");
        assert_eq!(label(normalize(raw_score(&adverse_only(&better)))), "low");
        assert_eq!(label(normalize(raw_score(&adverse_only(&worse)))), "high");
    }
}
