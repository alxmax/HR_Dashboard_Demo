// implements: SIM-COMPANY-013
//! Prints a generated company as JSON: `generate <scenario> <seed> <headcount>`.
//! Used by tests/test_company_generator.py to compare with the wasm32 build.

use hr_sim::company;
use std::process::exit;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [name, seed, headcount] = args.as_slice() else {
        eprintln!("usage: generate <scenario> <seed> <headcount>");
        exit(2)
    };
    let Some(s) = company::scenario(name) else {
        eprintln!("unknown scenario {name}");
        exit(2)
    };
    match company::generate(s, seed.parse().unwrap(), headcount.parse().unwrap()) {
        Ok(c) => println!("{}", c.to_json()),
        Err(e) => {
            eprintln!("{e}");
            exit(1)
        }
    }
}
