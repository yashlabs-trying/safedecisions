use safedecisions::compile::Program;
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use safedecisions::verify::{self, VerdictKind};
use serde_json::json;

fn inference() -> Program {
    let text = std::fs::read_to_string("examples/inference_scaling.json").unwrap();
    Program::compile(&DomainSpec::from_json_str(&text).unwrap()).unwrap()
}

fn by_label(prog: &Program, l: &str) -> usize {
    prog.find_action_by_label(l).unwrap().id
}

#[test]
fn immediate_safe_but_future_unsafe() {
    let prog = inference();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let scale0 = by_label(&prog, "scale(api,1)");
    // single step: invariants hold
    let one = verify::check_action(&prog, &start, scale0).unwrap();
    assert_eq!(one.kind, VerdictKind::Safe, "{}", one.reason);
    // within two steps an adversary can overload the reduced capacity
    let look = verify::check_action_lookahead(&prog, &start, scale0, 2, 10_000).unwrap();
    assert_eq!(look.kind, VerdictKind::Unsafe, "{}", look.reason);
    assert!(!look.counterexample.is_empty());
}

#[test]
fn plan_check_returns_counterexample() {
    let prog = inference();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let plan = vec![by_label(&prog, "scale(api,1)"), by_label(&prog, "set_load(api,9.0)")];
    let v = verify::check_plan(&prog, &start, &plan).unwrap();
    assert_eq!(v.kind, VerdictKind::Unsafe);
    assert_eq!(v.counterexample.len(), 2, "counterexample must include both steps");
    let last = v.counterexample.last().unwrap();
    assert!(!last.violations.is_empty(), "violating step must name the invariant");

    let safe = vec![by_label(&prog, "scale(api,3)")];
    let v2 = verify::check_plan(&prog, &start, &safe).unwrap();
    assert_eq!(v2.kind, VerdictKind::Safe, "{}", v2.reason);
}

#[test]
fn reachability_finds_forbidden_state() {
    let prog = inference();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let v = verify::check_reachability(&prog, &start, "utilization > 1.0", 2, 10_000).unwrap();
    assert_eq!(v.kind, VerdictKind::Unsafe, "{}", v.reason);
    assert!(!v.counterexample.is_empty());
    // an impossible condition with enough budget is exhaustively safe
    let safe = verify::check_reachability(&prog, &start, "utilization > 100.0", 3, 100_000).unwrap();
    assert_eq!(safe.kind, VerdictKind::Safe, "{}", safe.reason);
    assert!(safe.stats.complete);
}

#[test]
fn budget_exhaustion_is_unknown_not_safe() {
    let prog = inference();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let v = verify::check_reachability(&prog, &start, "utilization > 100.0", 20, 0).unwrap();
    assert_eq!(v.kind, VerdictKind::Unknown);
    assert!(!v.stats.complete);
}

#[test]
fn unmodeled_action_is_unknown() {
    let prog = inference();
    let text = std::fs::read_to_string("examples/inference_scaling.json")
        .unwrap()
        .replace(
            "\"name\": \"set_load\",",
            "\"name\": \"set_load\",\n      \"unmodeled\": true,",
        );
    let prog2 = Program::compile(&DomainSpec::from_json_str(&text).unwrap()).unwrap();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let id = by_label(&prog2, "set_load(api,9.0)");
    let v = verify::check_action(&prog2, &start, id).unwrap();
    assert_eq!(v.kind, VerdictKind::Unknown);
}

#[test]
fn selected_action_counterexample_replays_to_violation() {
    let prog = inference();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let v = verify::check_reachability(&prog, &start, "utilization > 1.0", 3, 50_000).unwrap();
    assert_eq!(v.kind, VerdictKind::Unsafe);
    // replay the counterexample on the reference executor
    let exec = safedecisions::exec::ReferenceExecutor::new(&prog);
    let mut s = exec.initial_state().unwrap();
    let mut last_violation = Vec::new();
    for step in &v.counterexample {
        let action = prog.find_action_by_label(&step.action).unwrap();
        let o = exec.step(&s, action).unwrap();
        last_violation = o
            .invariants
            .iter()
            .filter(|(_, ok)| !ok)
            .map(|(n, _)| n.clone())
            .collect();
        s = o.next;
    }
    assert!(!last_violation.is_empty(), "replayed counterexample no longer violates an invariant");
}

#[test]
fn compile_rejects_dependency_cycle() {
    let spec = json!({
        "name":"cycle",
        "variables":[
            {"name":"a","kind":"derived","type":"int","default":0},
            {"name":"b","kind":"derived","type":"int","default":0}
        ],
        "rules":[
            {"target":"a","expr":"b + 1"},
            {"target":"b","expr":"a + 1"}
        ],
        "actions":[{"name":"nop","effects":[]}]
    });
    let err = Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap());
    assert!(err.is_err(), "multi-rule cycles must be rejected");
}

#[test]
fn compile_rejects_unknown_reference_and_duplicate_writes() {
    let unknown = json!({
        "name":"u",
        "variables":[{"name":"x","kind":"state","type":"int","default":0}],
        "actions":[{"name":"a","effects":[{"target":"x","value":"y + 1"}]}]
    });
    assert!(Program::compile(&DomainSpec::from_json_str(&unknown.to_string()).unwrap()).is_err());

    let dup = json!({
        "name":"d",
        "variables":[{"name":"x","kind":"state","type":"int","default":0}],
        "actions":[{"name":"a","effects":[
            {"target":"x","value":"1"},
            {"target":"x","value":"2"}
        ]}]
    });
    assert!(Program::compile(&DomainSpec::from_json_str(&dup.to_string()).unwrap()).is_err());
}

#[test]
fn compile_rejects_aggregate_self_reference() {
    let spec = json!({
        "name":"selfagg",
        "types":{"S":["a","b"]},
        "variables":[
            {"name":"v","kind":"derived","type":"int","entity":"S","default":0}
        ],
        "rules":[{"target":"v","foreach":"S","expr":"sum(?y in S, v(?y))"}],
        "actions":[{"name":"nop","effects":[]}]
    });
    assert!(Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap()).is_err());
}
