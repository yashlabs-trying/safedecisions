use safedecisions::compile::Program;
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use safedecisions::verify::{self, VerdictKind};
use serde_json::json;

fn compile(spec: &serde_json::Value) -> Result<Program, safedecisions::EngineError> {
    Program::compile(&DomainSpec::from_json_str(&spec.to_string())?)
}

#[test]
fn malformed_json_is_rejected() {
    assert!(DomainSpec::from_json_str("{not json").is_err());
}

#[test]
fn deep_nesting_fails_gracefully() {
    let deep = format!("{}{}{}", "(".repeat(600), "true", ")".repeat(600));
    let spec = json!({
        "name":"deep",
        "variables":[{"name":"x","kind":"state","type":"int","default":0}],
        "actions":[{"name":"nop","effects":[]}],
        "invariants":[deep]
    });
    let err = compile(&spec);
    assert!(err.is_err(), "deep nesting must be rejected, not overflow the stack");
}

#[test]
fn integer_overflow_is_an_explicit_error() {
    let spec = json!({
        "name":"overflow",
        "variables":[{"name":"x","kind":"state","type":"int","default":9223372036854775807i64}],
        "actions":[{"name":"inc","effects":[{"target":"x","value":"x + 1"}]}],
        "horizon":2
    });
    let prog = compile(&spec).unwrap();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let exec = IncrementalExecutor::new(&prog);
    let err = exec.step(&start, &prog.actions[0]);
    assert!(err.is_err(), "overflow must not wrap silently");
    let v = verify::check_action(&prog, &start, prog.actions[0].id).unwrap();
    assert_eq!(v.kind, VerdictKind::Unknown, "unverifiable arithmetic must be UNKNOWN");
}

#[test]
fn division_by_zero_is_an_explicit_error() {
    let spec = json!({
        "name":"div0",
        "variables":[{"name":"y","kind":"state","type":"real","default":1.0}],
        "actions":[{"name":"bad","effects":[{"target":"y","value":"1.0 / 0.0"}]}]
    });
    let prog = compile(&spec).unwrap();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let v = verify::check_action(&prog, &start, prog.actions[0].id).unwrap();
    assert_eq!(v.kind, VerdictKind::Unknown);
}

#[test]
fn invalid_object_reference_is_rejected() {
    let spec = json!({
        "name":"badobj",
        "types":{"S":["a","b"]},
        "variables":[{"name":"v","kind":"state","type":"int","entity":"S","default":0}],
        "actions":[{"name":"set","effects":[{"target":"v","index":"nope","value":"1"}]}]
    });
    assert!(compile(&spec).is_err());
}

#[test]
fn grounding_explosion_is_rejected() {
    let spec = json!({
        "name":"explode",
        "variables":[{"name":"x","kind":"state","type":"int","default":0}],
        "actions":[{"name":"a","params":[{"name":"p","type":"int","min":0,"max":100000}],
                    "effects":[{"target":"x","value":"?p"}]}],
        "max_ground_actions": 10
    });
    assert!(compile(&spec).is_err());
}

#[test]
fn derived_target_cannot_be_written_by_an_action() {
    let spec = json!({
        "name":"write_derived",
        "variables":[
            {"name":"x","kind":"state","type":"int","default":0},
            {"name":"d","kind":"derived","type":"int","default":0}
        ],
        "rules":[{"target":"d","expr":"x + 1"}],
        "actions":[{"name":"a","effects":[{"target":"d","value":"5"}]}]
    });
    assert!(compile(&spec).is_err());
}

#[test]
fn out_of_bounds_state_value_is_rejected() {
    let spec = json!({
        "name":"bounds",
        "variables":[{"name":"x","kind":"state","type":"int","default":0,"min":0,"max":3}],
        "actions":[{"name":"a","effects":[{"target":"x","value":"10"}]}]
    });
    let prog = compile(&spec).unwrap();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let v = verify::check_action(&prog, &start, prog.actions[0].id).unwrap();
    assert_eq!(v.kind, VerdictKind::Unknown, "bound violation must not be SAFE");
}
