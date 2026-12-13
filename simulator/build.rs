// implements: SIM-SCORE-014
//! Turns `data/attrition_model.json` into Rust constants at build time, so the
//! WebAssembly module carries the model with no JSON parser at runtime.
//! Floats are written with `{:?}`, which round-trips every f64 exactly.

use sha2::{Digest, Sha256};
use std::{env, fmt::Write as _, fs, path::PathBuf};

const FEATURES: [&str; 6] = [
    "tenure_years",
    "comp_ratio",
    "perf_score",
    "days_since_review",
    "promotions_count",
    "training_hours_ytd",
];

fn floats(v: &serde_json::Value) -> Vec<f64> {
    v.as_array().unwrap().iter().map(|x| x.as_f64().unwrap()).collect()
}
fn ints(v: &serde_json::Value) -> Vec<i64> {
    v.as_array().unwrap().iter().map(|x| x.as_i64().unwrap()).collect()
}

fn main() {
    let path = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../data/attrition_model.json");
    println!("cargo:rerun-if-changed={}", path.display());
    let bytes = fs::read(&path).expect("data/attrition_model.json: run scripts/build_people_analytics.py first");
    let sha = Sha256::digest(&bytes).iter().fold(String::new(), |mut s, b| {
        let _ = write!(s, "{b:02x}");
        s
    });
    let m: serde_json::Value = serde_json::from_slice(&bytes).unwrap();

    let names: Vec<&str> = m["features"].as_array().unwrap().iter().map(|f| f.as_str().unwrap()).collect();
    assert_eq!(names, FEATURES, "feature order in the export changed; update the simulator");

    let (mut feature, mut left, mut right, mut threshold, mut leaf_path, mut start) =
        (vec![], vec![], vec![], vec![], vec![], vec![0usize]);
    for tree in m["trees"].as_array().unwrap() {
        let base = feature.len() as i64;
        // child indices become absolute; -1 (leaf) stays -1
        let rel = |v: Vec<i64>| v.into_iter().map(move |c| if c == -1 { -1 } else { c + base });
        feature.extend(ints(&tree["feature"]));
        left.extend(rel(ints(&tree["left"])));
        right.extend(rel(ints(&tree["right"])));
        threshold.extend(floats(&tree["threshold"]));
        leaf_path.extend(floats(&tree["leaf_path"]));
        start.push(feature.len());
    }

    let list = |v: &[f64]| v.iter().map(|x| format!("{x:?}")).collect::<Vec<_>>().join(",");
    let ilist = |v: &[i64]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(",");
    let ulist = |v: &[usize]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(",");
    let n = feature.len();
    let out = format!(
        "pub const MODEL_SHA256: &str = \"{sha}\";\n\
         pub const MAX_SAMPLES: usize = {ms};\n\
         pub const RAW_MIN: f64 = {rmin:?};\n\
         pub const RAW_MAX: f64 = {rmax:?};\n\
         pub const SCALER_MEAN: [f64; 6] = [{mean}];\n\
         pub const SCALER_SCALE: [f64; 6] = [{scale}];\n\
         pub static TREE_START: [usize; {nt}] = [{start}];\n\
         pub static FEATURE: [i8; {n}] = [{feature}];\n\
         pub static LEFT: [i32; {n}] = [{left}];\n\
         pub static RIGHT: [i32; {n}] = [{right}];\n\
         pub static THRESHOLD: [f64; {n}] = [{threshold}];\n\
         pub static LEAF_PATH: [f64; {n}] = [{leaf}];\n",
        ms = m["max_samples"].as_u64().unwrap(),
        rmin = m["raw_min"].as_f64().unwrap(),
        rmax = m["raw_max"].as_f64().unwrap(),
        mean = list(&floats(&m["scaler_mean"])),
        scale = list(&floats(&m["scaler_scale"])),
        nt = start.len(),
        start = ulist(&start),
        feature = ilist(&feature),
        left = ilist(&left),
        right = ilist(&right),
        threshold = list(&threshold),
        leaf = list(&leaf_path),
    );
    fs::write(PathBuf::from(env::var("OUT_DIR").unwrap()).join("model.rs"), out).unwrap();
}

