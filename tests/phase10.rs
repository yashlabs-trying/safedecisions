use safedecisions::{ir::DomainSpec, verify, IncrementalExecutor, Program, ReferenceExecutor};
use serde_json::json;

fn compile(v: serde_json::Value) -> Program {
    Program::compile(&serde_json::from_value::<DomainSpec>(v).unwrap()).unwrap()
}

#[test]
fn declaration_order() {
    let mut mismatches = 0;
    for kind in ["sum(?i in E, x(?i))", "count(?i in E, x(?i)>0)"] {
        for reverse in [false, true] {
            for old in [0, 1] {
                let mut vars = vec![
                    json!({"name":"pad","type":"int","entity":"E"}),
                    json!({"name":"x","type":"int","entity":"E","default":old,"min":0,"max":1}),
                ];
                if reverse {
                    vars.reverse();
                }
                vars.push(json!({"name":"total","type":"int","kind":"derived"}));
                let p = compile(json!({"name":"probe","types":{"E":["a","b","c","d"]},
                    "variables":vars,"rules":[{"target":"total","expr":kind}],
                    "actions":[{"name":"flip","effects":[{"target":"x","index":"b","value":"1-x(b)"}]}],
                    "reward":"total","invariants":[if old==0 {"total==0"} else {"total==4"}],
                    "terminations":["total==1 || total==3"]}));
                let r = ReferenceExecutor::new(&p);
                let expected = r.step(&r.initial_state().unwrap(), &p.actions[0]).unwrap();
                for adaptive in [false, true] {
                    let e = IncrementalExecutor::with_adaptive(&p, adaptive);
                    let s = e.initial_state().unwrap();
                    let out = e.step(&s, &p.actions[0]).unwrap();
                    let verdict = verify::check_action(&p, &s, 0).unwrap();
                    if out.next.to_vec() != expected.next
                        || out.reward != expected.reward
                        || out.invariants != expected.invariants
                        || out.terminated != expected.terminated
                        || verdict.kind.as_str() != "UNSAFE"
                    {
                        mismatches += 1;
                        println!("{kind} reverse={reverse} adaptive={adaptive} expected={expected:?} actual={out:?} verdict={:?}",verdict.kind);
                    }
                }
            }
        }
    }
    assert_eq!(mismatches, 0);
}

#[test]
fn prefix_overflow() {
    let p = compile(json!({"name":"overflow","types":{"E":["a","b","c","d"]},
        "variables":[{"name":"x","type":"int","entity":"E"},{"name":"total","type":"int","kind":"derived"}],
        "rules":[{"target":"total","expr":"sum(?i in E,x(?i))"}],
        "actions":[{"name":"set","effects":[{"target":"x","index":"a","value":"9223372036854775807"},
          {"target":"x","index":"c","value":"-1"}]},
          {"name":"inc","effects":[{"target":"x","index":"b","value":"1"}]}]}));
    let r = ReferenceExecutor::new(&p);
    let s = r
        .step(&r.initial_state().unwrap(), &p.actions[0])
        .unwrap()
        .next;
    assert!(r.step(&s, &p.actions[1]).is_err());
    for adaptive in [false, true] {
        let e = IncrementalExecutor::with_adaptive(&p, adaptive);
        let s = e
            .step(&e.initial_state().unwrap(), &p.actions[0])
            .unwrap()
            .next;
        assert!(e.step(&s, &p.actions[1]).is_err());
    }
}

#[test]
fn self_dependency() {
    let spec=DomainSpec::from_json_str(r#"{"name":"self","variables":[{"name":"x","type":"int","kind":"derived"}],"rules":[{"target":"x","expr":"x+1"}]}"#).unwrap();
    assert!(Program::compile(&spec).is_err());
}

#[test]
fn reversed_chain_and_mixed_dependencies() {
    let p = compile(json!({"name":"chain","types":{"E":["a","b","c","d"]},
        "variables":[{"name":"x","type":"int","entity":"E"},{"name":"y","kind":"derived","type":"int","entity":"E"},
        {"name":"z","kind":"derived","type":"int","entity":"E"},{"name":"g","type":"int"}],
        "rules":[{"target":"z","foreach":"E","expr":"y(?x)+g"},{"target":"y","foreach":"E","expr":"x(?x)+1"}],
        "actions":[{"name":"step","effects":[{"target":"x","index":"b","value":"x(b)+1"}]},
        {"name":"global","effects":[{"target":"g","value":"g+1"}]}]}));
    let r = ReferenceExecutor::new(&p);
    let mut expected = r.initial_state().unwrap();
    assert_eq!(expected[8].as_int().unwrap(), 1);
    let e = IncrementalExecutor::new(&p);
    let mut state = e.initial_state().unwrap();
    for i in 0..30 {
        let a = &p.actions[i % 2];
        expected = r.step(&expected, a).unwrap().next;
        state = e.step(&state, a).unwrap().next;
        assert_eq!(state.to_vec(), expected);
    }
}

#[test]
fn compact_graphs_match_permutation_oracle() {
    use safedecisions::compact::Assignment;
    for bits in 0..512 {
        let rows: Vec<Vec<usize>> = (0..3)
            .map(|i| (0..3).filter(|&j| bits & (1 << (3 * i + j)) != 0).collect())
            .collect();
        let mut oracle = false;
        for &i in &rows[0] {
            for &j in &rows[1] {
                for &k in &rows[2] {
                    oracle |= i != j && j != k && i != k;
                }
            }
        }
        let input = json!({"version":1,"slots":3,"dependencies":[[],[0],[1]],"compatibility":{"rows":rows}});
        let a = Assignment::parse(input.to_string().as_bytes())
            .unwrap()
            .solve()
            .unwrap();
        assert_eq!(a["found"], oracle);
        if oracle {
            assert_eq!(a["cost"], 3);
        }
    }
    let mut v = json!({"version":1,"slots":2,"dependencies":[[1],[0]],"compatibility":"complete"});
    assert_eq!(
        Assignment::parse(v.to_string().as_bytes())
            .unwrap()
            .solve()
            .unwrap()["found"],
        false
    );
    for bad in [
        json!({"rows":[[0],[0,0]]}),
        json!({"rows":[[2],[]]}),
        json!("bad"),
    ] {
        v["compatibility"] = bad;
        assert!(Assignment::parse(v.to_string().as_bytes()).is_err());
    }
    v["compatibility"] = json!("complete");
    v["cost"] = json!(2);
    assert!(Assignment::parse(v.to_string().as_bytes()).is_err());
}

#[test]
fn branch_cancel_reset() {
    use safedecisions::session::Session;
    use std::{
        sync::atomic::{AtomicBool, Ordering},
        time::{Duration, Instant},
    };
    let p = compile(
        json!({"name":"steps","variables":[{"name":"x","type":"int"}],
        "actions":[{"name":"go","effects":[{"target":"x","value":"x+1"}]}],
        "invariants":["x<3"],"terminations":["x==2"],"goal":"x==2"}),
    );
    let cancel = AtomicBool::new(false);
    let mut s = Session::new(&p, 10, Instant::now() + Duration::from_secs(10), &cancel).unwrap();
    let root = s.observe().fork();
    s.step(0).unwrap();
    let mut f = s.fork().unwrap();
    assert_eq!(f.step(0).unwrap().goal, Some(true));
    assert!(f.step(0).is_err());
    assert_ne!(s.observe().hash(), f.observe().hash());
    cancel.store(true, Ordering::Relaxed);
    assert!(s.step(0).unwrap_err().to_string().contains("CANCELLED"));
    cancel.store(false, Ordering::Relaxed);
    assert_eq!(s.observe().get(0).as_int().unwrap(), 1);
    s.reset().unwrap();
    assert!(s.observe().same(&root));
    assert_eq!(s.verify(&[0, 0]).unwrap().kind.as_str(), "SAFE");
    assert!(s.verify(&[0, 0, 0]).is_err());
}

#[test]
fn counterfactuals_retain_profitable_cycles_and_report_errors() {
    let mut input = json!({"name":"repeat","variables":[{"name":"x","type":"int","default":1}],
        "actions":[{"name":"stay"}],"reward":"x"});
    for error in [false, true] {
        if error {
            input["actions"]
                .as_array_mut()
                .unwrap()
                .push(json!({"name":"bad",
                "effects":[{"target":"x","value":"1 % (x - 1)"}]}));
        }
        let p = compile(input.clone());
        let root = IncrementalExecutor::new(&p).initial_state().unwrap();
        let r = verify::compare(&p, &root, &[0], 5, 50).unwrap();
        assert_eq!(r.alternatives[0].best_reward, 5.);
        assert_eq!(r.alternatives[0].complete, !error);
        assert!(!verify::compare(&p, &root, &[0], 5, 0).unwrap().alternatives[0].complete);
    }
}

#[test]
fn randomized_sources_and_ordered_reals() {
    let mut seed = 64359u64;
    for _ in 0..32 {
        let mut vars = vec![
            json!({"name":"x","type":"int","entity":"E","min":-8,"max":8}),
            json!({"name":"y","type":"int","entity":"E","min":-8,"max":8}),
            json!({"name":"r","type":"real","entity":"E"}),
            json!({"name":"cnt","type":"int","kind":"derived"}),
            json!({"name":"sx","type":"int","kind":"derived"}),
            json!({"name":"mixed","type":"int","kind":"derived"}),
            json!({"name":"real_sum","type":"real","kind":"derived"}),
        ];
        for j in (1..vars.len()).rev() {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            vars.swap(j, (seed >> 32) as usize % (j + 1));
        }
        let p = compile(
            json!({"name":"shuffle","types":{"E":["a","b","c","d","e","f","g","h"]},
            "variables":vars,
            "rules":[{"target":"cnt","expr":"count(?i in E,x(?i)>y(?i))"},
                     {"target":"sx","expr":"sum(?i in E,x(?i))"},
                     {"target":"mixed","expr":"sum(?i in E,x(?i)+y(?i))"},
                     {"target":"real_sum","expr":"sum(?i in E,r(?i))"}],
            "actions":[{"name":"pair","effects":[{"target":"x","index":"c","value":"-2"},
                 {"target":"y","index":"c","value":"-3"}]},
                {"name":"large","effects":[{"target":"r","index":"a","value":"10000000000000000.0"},
                {"target":"r","index":"c","value":"-10000000000000000.0"}]},
                {"name":"small","effects":[{"target":"r","index":"b","value":"1.0"}]},
                {"name":"denied","requires":["false"]}],
            "invariants":["cnt>=0","mixed<=0"],"reward":"sx+cnt"}),
        );
        let r = ReferenceExecutor::new(&p);
        for adaptive in [true, false] {
            let e = IncrementalExecutor::with_adaptive(&p, adaptive);
            let mut state = e.initial_state().unwrap();
            for id in [0, 1, 2, 0, 3] {
                let a = &p.actions[id];
                let expected = r.step(&state.to_vec(), a);
                let actual = e.step(&state, a);
                match (expected, actual) {
                    (Ok(x), Ok(y)) => {
                        assert_eq!(x.next, y.next.to_vec());
                        assert_eq!(x.reward, y.reward);
                        assert_eq!(x.invariants, y.invariants);
                        assert_eq!(x.terminated, y.terminated);
                        state = y.next;
                    }
                    (Err(x), Err(y)) => assert_eq!(x.to_string(), y.to_string()),
                    _ => panic!("reference disagreement"),
                }
            }
        }
    }
}

#[test]
fn relevance_must_include_permissions_or_fall_back() {
    use safedecisions::{search, SearchAlgorithm, SearchConfig};
    let mut spec = json!({"name":"perm","variables":[{"name":"a","type":"bool"},{"name":"b","type":"bool"}],
        "actions":[{"name":"grant","effects":[{"target":"a","value":"true"}]},
            {"name":"finish","requires":["a"],"effects":[{"target":"b","value":"true"}]},
            {"name":"noop"}],"goal":"b"});
    for protect in [false, true] {
        if protect {
            spec["invariants"] = json!(["!a"]);
        }
        let p = compile(spec.clone());
        let state = IncrementalExecutor::new(&p).initial_state().unwrap();
        let result = search::plan(
            &p,
            &state,
            &SearchConfig {
                algorithm: SearchAlgorithm::Ucs,
                ..Default::default()
            },
        )
        .unwrap();
        assert_eq!(result.found, !protect);
        assert_eq!(
            result.candidate_actions,
            if protect { None } else { Some(2) }
        );
    }
}

#[test]
fn large_siblings_and_chunk_boundaries() {
    use safedecisions::{State, Value};
    for n in [16_383, 16_384, 65_535, 65_536, 100_000] {
        let original = vec![Value::Int(0); n];
        let root = State::from_values(&original);
        let mut left = root.fork();
        let mut right = root.fork();
        let boundary = root.chunk_size();
        left.set(boundary - 1, Value::Int(1));
        right.set(boundary, Value::Int(1));
        assert_eq!(root.to_vec(), original);
        assert!(!left.same(&right));
        assert!(State::from_vec(left.to_vec(), 64).same(&left));
        assert!(State::from_vec(right.to_vec(), 64).same(&right));
    }
}
