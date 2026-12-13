//! Release-only comparison harness. Build the identical source against both revisions.
use safedecisions::{ir::DomainSpec, IncrementalExecutor, Program, ReferenceExecutor, State};
use serde_json::json;
use std::{hint::black_box, time::Instant};

fn sample(n: usize, k: usize, mode: &str) {
    let names: Vec<_> = (0..n).map(|i| format!("e{i}")).collect();
    let mut variables = vec![
        json!({"name":"x","type":"int","entity":"E","min":0,"max":10}),
        json!({"name":"g","type":"int"}),
    ];
    let mut rules = vec![];
    let mut inv = vec![];
    if mode == "sum" {
        variables.push(json!({"name":"total","kind":"derived","type":"int"}));
        rules.push(json!({"target":"total","expr":"sum(?i in E,x(?i))"}));
    } else if mode == "invariant" {
        inv.push("forall(?i in E,x(?i)>=0)");
    } else {
        let depth = if mode == "chain" || mode == "fan" {
            8
        } else {
            1
        };
        for j in 0..depth {
            let target = format!("d{j}");
            let source = if j == 0 || mode == "fan" {
                "x".into()
            } else {
                format!("d{}", j - 1)
            };
            let expr = if mode == "mixed" {
                "x(?x)+g".into()
            } else {
                format!("{source}(?x)+1")
            };
            variables.push(json!({"name":target,"kind":"derived","entity":"E","type":"int"}));
            rules.push(json!({"target":target,"foreach":"E","expr":expr}));
        }
    }
    let effects: Vec<_> = names
        .iter()
        .take(k)
        .map(|s| json!({"target":"x","index":s,"value":"1"}))
        .collect();
    let spec:DomainSpec=serde_json::from_value(json!({"name":"kernel","types":{"E":names},
        "variables":variables,"rules":rules,"invariants":inv,"actions":[{"name":"write","effects":effects}]})).unwrap();
    let p = Program::compile(&spec).unwrap();
    let action = &p.actions[0];
    let r = ReferenceExecutor::new(&p);
    let start = r.initial_state().unwrap();
    let state = State::from_values(&start);
    let expected = r.step(&start, action).unwrap();
    let run = |adaptive| {
        let e = IncrementalExecutor::with_adaptive(&p, adaptive);
        let out = e.step(&state, action).unwrap();
        assert_eq!(out.next.to_vec(), expected.next);
        assert_eq!(out.invariants, expected.invariants);
        let count = (20000 / (k + 1)).clamp(1, 100);
        let t = Instant::now();
        for _ in 0..count {
            black_box(e.step(&state, action).unwrap());
        }
        (
            t.elapsed().as_secs_f64() * 1e6 / count as f64,
            out.rule_slots_evaluated,
        )
    };
    for rep in 0..5 {
        let t = Instant::now();
        black_box(r.step(&start, action).unwrap());
        let reference_us = t.elapsed().as_secs_f64() * 1e6;
        let (adaptive, inc) = if rep % 2 == 0 {
            (run(true), run(false))
        } else {
            let i = run(false);
            (run(true), i)
        };
        let t = Instant::now();
        for _ in 0..100 {
            black_box(state.fork());
        }
        println!(
            "{}",
            json!({"n":n,"k":k,"mode":mode,"rep":rep,"reference_us":reference_us,
            "adaptive_us":adaptive.0,"inc_us":inc.0,"rule_slots":adaptive.1,
            "fork_us":t.elapsed().as_secs_f64()*1e4,"changed":expected.changed_slots.len()})
        );
    }
}

fn main() {
    for n in [100, 1000, 10000, 100000] {
        let mut changes = vec![1, (n / 1000).max(1), n / 100, n / 10, n / 4, n / 2, n];
        changes.dedup();
        for k in changes {
            for mode in ["local", "sum", "mixed", "chain", "fan", "invariant"] {
                sample(n, k, mode);
            }
        }
    }
}
