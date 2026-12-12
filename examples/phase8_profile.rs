//! Paired in-process measurements, same parsed spec, same original IDs and verifier.
use safedecisions::{assign, ir::DomainSpec, verify, IncrementalExecutor, Program, SearchConfig};
use serde_json::json;
use std::{env, path::Path, time::Instant};

fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1e3
}

fn main() {
    let path = env::args().nth(1).unwrap();
    for sample in 0..5 {
        let begin = Instant::now();
        let mut spec = DomainSpec::load(Path::new(&path)).unwrap();
        let load = ms(begin);
        let cfg = SearchConfig { horizon: spec.horizon as usize, ..Default::default() };
        let start = Instant::now();
        let res = assign::select(&spec, &cfg).unwrap().unwrap();
        let selection = ms(start);
        assert!(res.found);
        for projected in [false, true] {
            let start = Instant::now();
            let ids = if projected {
                spec.actions = res.actions.iter().map(|&i| spec.actions[i].clone()).collect();
                (0..res.actions.len()).collect()
            } else {
                res.actions.clone()
            };
            let projection = ms(start);
            let t = Instant::now();
            let prog = Program::compile(&spec).unwrap();
            let compile = ms(t);
            let t = Instant::now();
            let init = IncrementalExecutor::new(&prog).initial_state().unwrap();
            let initialize = ms(t);
            let verdict = verify::check_plan(&prog, &init, &ids).unwrap();
            assert_eq!(verdict.kind.as_str(), "SAFE");
            let t = Instant::now();
            drop(prog);
            let drop_ms = ms(t);
            println!("{}", json!({"sample":sample, "projected":projected, "load_ms":load,
                "selection_ms":selection, "matching_ms":res.elapsed_ms, "project_ms":projection,
                "compile_ms":compile, "init_ms":initialize, "verify_ms":verdict.stats.elapsed_ms,
                "drop_ms":drop_ms}));
        }
    }
}
