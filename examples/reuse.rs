//! One-shot batched measurement, independent of the installed CLI.
use safedecisions::{
    compact::Assignment, ir::DomainSpec, session::Session, Program, ReferenceExecutor,
};
use serde_json::json;
use std::{
    fs,
    hint::black_box,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};

fn main() {
    for file in std::env::args().skip(1) {
        let bytes = fs::read(&file).unwrap();
        let a = Assignment::parse(&bytes).unwrap();
        for rep in 0..10 {
            let stamp = Instant::now();
            let out = a.solve().unwrap();
            let warm_ms = stamp.elapsed().as_secs_f64() * 1000.;
            assert_eq!(out["found"], true);
            let t = Instant::now();
            let other = Assignment::parse(&bytes).unwrap().solve().unwrap();
            let cold_ms = t.elapsed().as_secs_f64() * 1000.;
            assert_eq!(other["action_ids"], out["action_ids"]);
            println!(
                "{}",
                json!({"file":file,"rep":rep,"warm_ms":warm_ms,"cold_ms":cold_ms,
                "solve_ms":out["elapsed_ms"],"n":out["cost"]})
            );
        }
    }
    let mut actions = vec![json!({"name":"advance","effects":[{"target":"x","value":"x+1"}]})];
    for i in 1..=64 {
        actions.push(json!({"name":format!("finish{i}"),"pre":["x==32"],"cost":i,
                            "effects":[{"target":"x","value":(i+32).to_string()}]}));
    }
    let spec: DomainSpec = serde_json::from_value(
        json!({"name":"prefix","variables":[{"name":"x","type":"int"}],
        "actions":actions,"reward":"x","goal":"x>32"}),
    )
    .unwrap();
    let p = Program::compile(&spec).unwrap();
    let cancel = AtomicBool::new(false);
    let root = Session::new(
        &p,
        1000000,
        Instant::now() + Duration::from_secs(30),
        &cancel,
    )
    .unwrap();
    let r = ReferenceExecutor::new(&p);
    let mut expected = r.initial_state().unwrap();
    for _ in 0..32 {
        expected = r.step(&expected, &p.actions[0]).unwrap().next;
    }
    for rep in 0..10 {
        for shared in [rep % 2 == 0, rep % 2 != 0] {
            let t = Instant::now();
            let mut prefix = root.fork().unwrap();
            if shared {
                for _ in 0..32 {
                    prefix.step(0).unwrap();
                }
            }
            let mut predictions = Vec::new();
            for i in 1..=64 {
                let mut branch = prefix.fork().unwrap();
                if !shared {
                    for _ in 0..32 {
                        branch.step(0).unwrap();
                    }
                }
                let out = branch.step(i).unwrap();
                predictions.push((out, branch.observe().get(0)));
            }
            let us = t.elapsed().as_secs_f64() * 1e6;
            for (e, v) in &predictions {
                let other = r.step(&expected, &p.actions[e.action]).unwrap();
                assert_eq!(v, &other.next[0]);
                assert_eq!(e.reward, other.reward);
                assert_eq!(e.goal, Some(true));
            }
            let best = predictions
                .iter()
                .min_by_key(|(e, _)| e.cost as u64)
                .unwrap();
            let mut path = vec![0; 32];
            path.push(best.0.action);
            assert_eq!(root.verify(&path).unwrap().kind.as_str(), "SAFE");
            println!(
                "{}",
                json!({"shared":shared,"us":us,"rep":rep,"transitions":if shared{96}else{2112},
                "selected_cost":32.+best.0.cost,"evidence":black_box(&best.0)})
            );
        }
    }
}
