// implements: SIM-SCORE-014, SIM-COMPANY-013, SIM-DASHBOARD-015
//! Company simulator for the HR dashboard. Compiled to WebAssembly and inlined
//! into `dashboard_demo.html`; see requirements/SIM-*.md.

pub mod company;
pub mod date;
pub mod json;
pub mod rng;
pub mod score;
pub mod teams;

/// WebAssembly exports. Numbers in and out, so the page needs no glue code;
/// generate() leaves its JSON in a buffer the page reads through output_ptr().
#[cfg(target_arch = "wasm32")]
mod wasm {
    use crate::{company, score};
    use std::cell::RefCell;

    thread_local! {
        static OUTPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    }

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

    /// Risk 0..1 of a simulated employee: adverse deviations only.
    #[no_mangle]
    pub extern "C" fn adverse_risk_x(x0: f64, x1: f64, x2: f64, x3: f64, x4: f64, x5: f64) -> f64 {
        score::adverse_risk(&[x0, x1, x2, x3, x4, x5])
    }

    /// Adverse deviation of feature i, in standard deviations (0 when favourable).
    /// The dashboard lists the largest ones as an employee's top signals.
    #[no_mangle]
    pub extern "C" fn adverse_z_x(x0: f64, x1: f64, x2: f64, x3: f64, x4: f64, x5: f64, i: u32) -> f64 {
        score::adverse_only(&score::standardize(&[x0, x1, x2, x3, x4, x5])).get(i as usize).copied().unwrap_or(0.0)
    }

    /// Addresses of the sha256 hex digests of the embedded model files. Exporting
    /// them keeps the digests in the module, where a test compares them with data/.
    #[no_mangle]
    pub extern "C" fn model_sha256_ptr() -> *const u8 {
        score::MODEL_SHA256.as_ptr()
    }

    #[no_mangle]
    pub extern "C" fn team_rules_sha256_ptr() -> *const u8 {
        crate::teams::RULES_SHA256.as_ptr()
    }

    /// Generates a company; scenario is an index into company::SCENARIOS.
    /// Returns the JSON length in bytes, or 0 when an input is out of range.
    #[no_mangle]
    pub extern "C" fn generate(scenario: u32, seed: u32, headcount: u32) -> u32 {
        let Some(s) = company::SCENARIOS.get(scenario as usize) else { return 0 };
        let json = match company::generate(s, seed, headcount) {
            Ok(c) => c.to_json().into_bytes(),
            Err(_) => Vec::new(),
        };
        OUTPUT.with(|o| {
            *o.borrow_mut() = json;
            o.borrow().len() as u32
        })
    }

    /// Address of the JSON the last generate() call wrote.
    #[no_mangle]
    pub extern "C" fn output_ptr() -> *const u8 {
        OUTPUT.with(|o| o.borrow().as_ptr())
    }
}
