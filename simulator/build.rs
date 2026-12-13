// implements: SIM-SCORE-014, SIM-COMPANY-013
//! Turns the models the pipeline exported (`data/attrition_model.json`,
//! `data/cluster_model.json`) into Rust constants at build time, so the
//! WebAssembly module carries them with no JSON parser at runtime.
//! Floats are written with `{:?}`, which round-trips every f64 exactly.

use sha2::{Digest, Sha256};
use std::{env, fmt::Write as _, fs, path::PathBuf};

const ATTRITION_FEATURES: [&str; 6] = [
    "tenure_years",
    "comp_ratio",
    "perf_score",
    "days_since_review",
    "promotions_count",
    "training_hours_ytd",
];
const CLUSTER_FEATURES: [&str; 5] = [
    "avg_perf_score",
    "avg_kpi_attainment",
    "on_track_pct",
    "avg_completion_pct",
    "avg_comp_ratio",
];

fn floats(v: &serde_json::Value) -> Vec<f64> {
    v.as_array().unwrap().iter().map(|x| x.as_f64().unwrap()).collect()
}
fn ints(v: &serde_json::Value) -> Vec<i64> {
    v.as_array().unwrap().iter().map(|x| x.as_i64().unwrap()).collect()
}
fn strs(v: &serde_json::Value) -> Vec<&str> {
    v.as_array().unwrap().iter().map(|x| x.as_str().unwrap()).collect()
}
fn list(v: &[f64]) -> String {
    v.iter().map(|x| format!("{x:?}")).collect::<Vec<_>>().join(",")
}
fn join<T: ToString>(v: &[T]) -> String {
    v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(",")
}

/// Reads one exported model and returns it with the sha256 of its bytes.
fn read_model(name: &str) -> (serde_json::Value, String) {
    let path = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../data").join(name);
    println!("cargo:rerun-if-changed={}", path.display());
    let bytes = fs::read(&path).unwrap_or_else(|_| panic!("data/{name}: run scripts/build_people_analytics.py first"));
    let sha = Sha256::digest(&bytes).iter().fold(String::new(), |mut s, b| {
        let _ = write!(s, "{b:02x}");
        s
    });
    (serde_json::from_slice(&bytes).unwrap(), sha)
}

fn attrition() -> String {
    let (m, sha) = read_model("attrition_model.json");
    assert_eq!(strs(&m["features"]), ATTRITION_FEATURES, "attrition feature order changed; update the simulator");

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
    let n = feature.len();
    format!(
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
        start = join(&start),
        feature = join(&feature),
        left = join(&left),
        right = join(&right),
        threshold = list(&threshold),
        leaf = list(&leaf_path),
    )
}

fn cluster() -> String {
    let (m, sha) = read_model("cluster_model.json");
    assert_eq!(strs(&m["features"]), CLUSTER_FEATURES, "cluster feature order changed; update the simulator");
    let centroids: Vec<String> =
        m["centroids"].as_array().unwrap().iter().map(|c| format!("[{}]", list(&floats(c)))).collect();
    let names: Vec<String> = strs(&m["names"]).iter().map(|s| format!("{s:?}")).collect();
    format!(
        "pub const CLUSTER_SHA256: &str = \"{sha}\";\n\
         pub const CLUSTER_MEAN: [f64; 5] = [{mean}];\n\
         pub const CLUSTER_SCALE: [f64; 5] = [{scale}];\n\
         pub const CENTROIDS: [[f64; 5]; {k}] = [{centroids}];\n\
         pub const CLUSTER_NAMES: [&str; {k}] = [{names}];\n",
        mean = list(&floats(&m["scaler_mean"])),
        scale = list(&floats(&m["scaler_scale"])),
        k = centroids.len(),
        centroids = centroids.join(","),
        names = names.join(","),
    )
}

fn main() {
    let out = PathBuf::from(env::var("OUT_DIR").unwrap());
    fs::write(out.join("model.rs"), attrition()).unwrap();
    fs::write(out.join("cluster.rs"), cluster()).unwrap();
}
