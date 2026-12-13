// implements: SIM-SCORE-014
//! Parity harness for tests/test_rust_parity.py. Reads one row per line from
//! stdin: `x` and six raw feature values, or `z` and six standardized values.
//! Prints each row's raw anomaly score with full precision.

use hr_sim::score;
use std::io::{self, BufRead, Write};

fn main() {
    let stdout = io::stdout();
    let mut out = stdout.lock();
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut parts = line.split_whitespace();
        let kind = parts.next().expect("empty line");
        let v: Vec<f64> = parts.map(|p| p.parse().unwrap()).collect();
        let row: [f64; 6] = v.try_into().expect("six values per row");
        let z = match kind {
            "x" => score::standardize(&row),
            "z" => row,
            other => panic!("unknown row kind {other}"),
        };
        writeln!(out, "{:?}", score::raw_score(&z)).unwrap();
    }
}
