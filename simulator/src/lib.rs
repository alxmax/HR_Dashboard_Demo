// implements: SIM-SCORE-014
//! Company simulator for the HR dashboard. Compiled to WebAssembly and inlined
//! into `dashboard_demo.html`; see requirements/SIM-COMPANY-013.md.

pub mod score;

/// WebAssembly exports. Scalars only, so the page needs no glue code.
#[cfg(target_arch = "wasm32")]
mod wasm {
    use crate::score;

    /// Raw anomaly score of one standardized row (two-sided, as the pipeline scores).
    #[no_mangle]
    pub extern "C" fn raw_score_z(z0: f64, z1: f64, z2: f64, z3: f64, z4: f64, z5: f64) -> f64 {
        score::raw_score(&[z0, z1, z2, z3, z4, z5])
    }

    /// Raw anomaly score of one row of raw features (standardized with the exported scaler).
    #[no_mangle]
    pub extern "C" fn raw_score_x(x0: f64, x1: f64, x2: f64, x3: f64, x4: f64, x5: f64) -> f64 {
        score::raw_score(&score::standardize(&[x0, x1, x2, x3, x4, x5]))
    }
}
