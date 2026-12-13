use safedecisions::{ir::DomainSpec, session::Session, Program, ReferenceExecutor, State, Value};
use serde_json::json;
use std::{
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
fn compile(spec: serde_json::Value) -> Program {
    Program::compile(&serde_json::from_value::<DomainSpec>(spec).unwrap()).unwrap()
}
fn session<'a>(p: &'a Program, c: &'a AtomicBool) -> Session<'a> {
    Session::new(p, 100000, Instant::now() + Duration::from_secs(30), c).unwrap()
}
#[test]
fn differential_branch_sequences() {
    let names: Vec<_> = (0..64).map(|i| format!("e{i}")).collect();
    let mut actions =
        vec![json!({"name":"switch","effects":[{"target":"limit","value":"3 - limit"}]})];
    for (i, name) in names.iter().enumerate() {
        for key in ["x", "alive"] {
            actions.push(json!({"name":format!("{key}{i}"),"effects":[{"target":key,"index":name,"value":format!("1 - {key}({name})")}]}));
        }
    }
    let p = compile(
        json!({"name":"differential","types":{"E":names},"variables":[
 {"name":"x","entity":"E","type":"int","min":0,"max":1},
 {"name":"alive","entity":"E","type":"int","default":1},
 {"name":"limit","type":"int","default":2},
 {"name":"d","entity":"E","kind":"derived","type":"int"},
 {"name":"z","entity":"E","kind":"derived","type":"int"},
 {"name":"total","kind":"derived","type":"int"}],
 "rules":[{"foreach":"E","target":"z","expr":"d(?x)+1"},{"foreach":"E","target":"d","expr":"x(?x)*alive(?x)"},{"target":"total","expr":"sum(?i in E,x(?i))"}],
 "invariants":["forall(?i in E,z(?i)<=limit)","forall(?j in E,x(?j)+alive(?j)<=2)","total<=40","exists(?e in E,alive(?e)==1)"],
 "reward":"total","actions":actions}),
    );
    let cancel = AtomicBool::new(false);
    let mut s = session(&p, &cancel);
    let oracle = ReferenceExecutor::new(&p);
    let mut rng = 19u64;
    for i in 0..4000 {
        if i == 2000 {
            s.set_replay_cache(true);
        }
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
        if i % 401 == 0 {
            s.reset().unwrap();
        }
        let id = (rng >> 32) as usize % p.actions.len();
        let parent = s.observe().to_vec();
        let expected = oracle.step(&parent, &p.actions[id]).unwrap();
        for j in 0..2 {
            let mut branch = s.fork().unwrap();
            let actual = branch.step(id);
            if expected.invariants.iter().all(|x| x.1) {
                let v = actual.unwrap();
                assert_eq!(
                    (v.reward, v.terminated, &v.invariants),
                    (expected.reward, expected.terminated, &expected.invariants)
                );
                assert_eq!(branch.observe().to_vec(), expected.next);
                assert_eq!(
                    branch.observe().hash(),
                    State::from_values(&expected.next).hash()
                );
                assert_eq!(s.observe().to_vec(), parent);
                if j == 1 && i % 5 != 0 {
                    s = branch;
                }
            } else {
                assert!(matches!(
                    actual,
                    Err(safedecisions::EngineError::InvariantViolation { .. })
                ));
                assert_eq!(parent, branch.observe().to_vec());
            }
        }
    }
}
#[test]
fn ordered_failure_before_later_evaluation_error() {
    let p = compile(
        json!({"name":"order","types":{"E":["a","b","c","d","e","f","g","h","i"]},
 "variables":[{"name":"x","entity":"E","type":"int","default":1}],
 "actions":[{"name":"bad","effects":[{"target":"x","index":"b","value":"0"},{"target":"x","index":"a","value":"-1"}]},
 {"name":"error","effects":[{"target":"x","index":"b","value":"0"}]}],
 "invariants":["forall(?i in E,1 % x(?i) == 0 && x(?i)>0)"]}),
    );
    let cancel = AtomicBool::new(false);
    let mut s = session(&p, &cancel);
    let old = s.observe().fork();
    assert!(matches!(
        s.step(0),
        Err(safedecisions::EngineError::InvariantViolation { .. })
    ));
    assert!(matches!(
        s.step(1),
        Err(safedecisions::EngineError::DivisionByZero(_))
    ));
    assert!(old.same(s.observe()));
}
#[test]
fn nested_snapshots_do_not_alias() {
    let mut current = State::from_values(&vec![Value::Int(0); 100000]);
    let root = current.fork();
    let mut checkpoints = vec![];
    for i in 0..1000 {
        checkpoints.push(current.fork());
        current.set(i, Value::Int(1));
    }
    for (i, prior) in checkpoints.into_iter().enumerate().rev() {
        current.set(i, Value::Int(0));
        assert_eq!(prior, current);
    }
    assert_eq!(current, root);
}
#[test]
fn budget_replay_cannot_bypass_work_charge() {
    let p = compile(
        json!({"name":"limit","variables":[{"name":"x","type":"int"}],"actions":[{"name":"noop"}]}),
    );
    let cancel = AtomicBool::new(false);
    let mut s = Session::new(&p, 1, Instant::now() + Duration::from_secs(60), &cancel).unwrap();
    s.set_replay_cache(true);
    s.step(0).unwrap();
    assert!(s
        .step(0)
        .unwrap_err()
        .to_string()
        .contains("RESOURCE_EXHAUSTED"));
}

#[test]
fn replay_tracks_exact_parent_action_and_session() {
    let p = compile(json!({"name":"cache","variables":[{"name":"x","type":"int"}],
        "actions":[{"name":"inc","effects":[{"target":"x","value":"x+1"}]},
                   {"name":"idle"}],"reward":"x","terminations":["x==2"]}));
    let flag = AtomicBool::new(false);
    let mut s = session(&p, &flag);
    let mut other = session(&p, &flag);
    s.set_replay_cache(true);
    let mut sibling = s.fork().unwrap();
    assert_eq!(s.step(0).unwrap().reward, 1.0);
    assert_eq!(sibling.step(0).unwrap().reward, 1.0);
    assert_eq!(s.replay_counts(), Some((1, 1)));
    assert!(s.step(0).unwrap().terminated);
    assert!(sibling.step(0).unwrap().terminated);
    assert!(sibling.step(0).is_err());
    sibling.reset().unwrap();
    assert_eq!(sibling.step(1).unwrap().reward, 0.0);
    assert_eq!(s.replay_counts(), Some((2, 3)));
    assert_eq!(other.replay_counts(), None);
    assert_eq!(other.step(0).unwrap().reward, 1.0);
    sibling.set_replay_cache(false);
    assert_eq!(s.replay_counts(), None);
}
