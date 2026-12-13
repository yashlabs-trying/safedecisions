use safedecisions::{
    ir::DomainSpec, search, value, verify, IncrementalExecutor, Program, SearchAlgorithm,
    SearchConfig, Value,
};
use serde_json::json;

fn terminal() -> Program {
    Program::compile(
        &serde_json::from_value(json!({
            "name":"terminal","variables":[{"name":"x","type":"int"}],
            "actions":[{"name":"inc","effects":[{"target":"x","value":"x+1"}]}],
            "terminations":["x == 1"],"invariants":["x < 2"],"goal":"x == 2"
        }))
        .unwrap(),
    )
    .unwrap()
}

#[test]
fn terminal_is_checked_but_never_extended() {
    let p = terminal();
    let s = IncrementalExecutor::new(&p).initial_state().unwrap();
    use verify::VerdictKind::{Safe, Unsafe};
    assert_eq!(verify::check_plan(&p, &s, &[0, 0]).unwrap().kind, Unsafe);
    assert_eq!(verify::check_plan(&p, &s, &[0]).unwrap().kind, Safe);
    assert_eq!(
        verify::check_reachability(&p, &s, "x == 1", 1, 10)
            .unwrap()
            .kind,
        Unsafe
    );
    assert_eq!(
        verify::check_reachability(&p, &s, "x == 2", 2, 10)
            .unwrap()
            .kind,
        Safe
    );
    assert_eq!(
        verify::check_action_lookahead(&p, &s, 0, 2, 10)
            .unwrap()
            .kind,
        Safe
    );
    let cfg = SearchConfig {
        algorithm: SearchAlgorithm::Ucs,
        avoid_unsafe: false,
        ..Default::default()
    };
    assert!(!search::plan(&p, &s, &cfg).unwrap().found);
}

#[test]
fn invalid_initial_state_cannot_be_certified() {
    let p = terminal();
    let mut s = IncrementalExecutor::new(&p).initial_state().unwrap();
    s.set(0, Value::Int(2));
    assert_eq!(
        verify::check_plan(&p, &s, &[]).unwrap().kind,
        verify::VerdictKind::Unsafe
    );
}

#[test]
fn cost_dominance_also_requires_depth_dominance() {
    let p = Program::compile(
        &serde_json::from_value(json!({
            "name":"limit","variables":[{"name":"x","type":"int"}],
            "actions":[
               {"name":"detour","pre":["x == 0"],"effects":[{"target":"x","value":"1"}]},
               {"name":"cheap","pre":["x == 1"],"effects":[{"target":"x","value":"2"}]},
               {"name":"last_detour","pre":["x == 2"],"effects":[{"target":"x","value":"4"}]},
               {"name":"direct","pre":["x == 0"],"effects":[{"target":"x","value":"5"}],"cost":4},
               {"name":"join","pre":["x == 5"],"effects":[{"target":"x","value":"4"}]},
               {"name":"finish","pre":["x == 4"],"effects":[{"target":"x","value":"3"}]}],
            "reward":"x","goal":"x == 3"
        }))
        .unwrap(),
    )
    .unwrap();
    let s = IncrementalExecutor::new(&p).initial_state().unwrap();
    for algorithm in [SearchAlgorithm::Ucs, SearchAlgorithm::Astar] {
        let cfg = SearchConfig {
            algorithm,
            horizon: 3,
            ..Default::default()
        };
        let res = search::plan(&p, &s, &cfg).unwrap();
        assert_eq!(res.actions, vec![3, 4, 5]);
        assert_eq!(res.total_reward, 12.0);
    }
}

#[test]
fn unknown_fields_negative_cost_and_extreme_ranges_fail_closed() {
    for a in [
        json!({"name":"x","require":["false"]}),
        json!({"name":"x","cost":-1}),
        json!({"name":"x","params":[{"name":"p","type":"int","min":i64::MIN,"max":i64::MAX}]}),
    ] {
        let spec = json!({"name":"bad","variables":[{"name":"v","type":"int"}],"actions":[a]});
        assert!(DomainSpec::from_json_str(&spec.to_string())
            .and_then(|d| Program::compile(&d))
            .is_err());
    }
}

#[test]
fn numeric_boundaries_are_explicit() {
    assert!(Value::real(f64::INFINITY).is_err());
    assert!(Value::Real(2f64.powi(63)).as_int().is_err());
    assert!(value::int_mod(Value::Int(i64::MIN), Value::Int(-1)).is_err());
    assert!(value::int_div(Value::Int(i64::MIN), Value::Int(-1)).is_err());
}

#[test]
fn rollout_returns_the_complete_witness() {
    let p = Program::compile(
        &serde_json::from_value(json!({
            "name":"rollout","variables":[{"name":"x","type":"int"}],
            "actions":[{"name":"inc","effects":[{"target":"x","value":"x+1"}]}],
            "goal":"x == 3"
        }))
        .unwrap(),
    )
    .unwrap();
    let s = IncrementalExecutor::new(&p).initial_state().unwrap();
    let cfg = SearchConfig {
        algorithm: SearchAlgorithm::Mcts,
        horizon: 3,
        max_expansions: 1,
        ..Default::default()
    };
    let r = search::plan(&p, &s, &cfg).unwrap();
    assert!(r.found);
    assert_eq!(r.actions, vec![0, 0, 0]);
}

#[test]
fn unicode_and_long_input_are_rejected_without_panics() {
    assert!(safedecisions::expr::parse_expr("1+ðŸŒ‘").is_err());
    assert!(safedecisions::expr::parse_expr(&"1+".repeat(8000)).is_err());
}

#[test]
fn exact_mixed_equality_and_ground_limit() {
    for i in [9007199254740993i64, -9007199254740993, i64::MAX] {
        assert_ne!(Value::Int(i), Value::Real(i as f64));
        assert!(Value::Int(i).as_f64().is_err());
    }
    assert_eq!(Value::Int(42), Value::Real(42.0));
    for input in [
        r#"{"name":"d","variables":[],"types":{"T":["x"],"T":["y"]}}"#,
        r#"{"name":"d","variables":[],"enums":{"T":["x","x"]}}"#,
        r#"{"name":"d","variables":[],"actions":[{"name":"a"},{"name":"a"}]}"#,
        r#"{"name":"d","variables":[],"max_ground_actions":2,"actions":[{"name":"a","params":[{"name":"b","type":"bool"}]},{"name":"b"}]}"#,
    ] {
        assert!(DomainSpec::from_json_str(input).and_then(|d| Program::compile(&d)).is_err());
    }
}
