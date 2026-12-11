use safedecisions::compile::Program;
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use serde_json::json;

fn compile(v: &serde_json::Value) -> Program {
    Program::compile(&DomainSpec::from_json_str(&v.to_string()).unwrap()).unwrap()
}

#[test]
fn negative_literal_precondition_is_folded_correctly() {
    let prog = compile(&json!({
        "name":"minus",
        "variables":[{"name":"x","kind":"state","type":"int","default":0,"min":-1,"max":5}],
        "actions":[{"name":"a","params":[{"name":"p","type":"int","values":[-1,0]}],
                    "pre":["?p == -1"],"effects":[{"target":"x","value":"?p"}]}],
        "horizon":2
    }));
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let a = prog.find_action_by_label("a(-1)").unwrap();
    assert!(IncrementalExecutor::new(&prog).check_action(&start, a).is_ok());
    let o = IncrementalExecutor::new(&prog).step(&start, a).unwrap();
    assert_eq!(o.next.get(0), safedecisions::Value::Int(-1));
}

#[test]
fn boolean_not_is_folded_correctly() {
    let prog = compile(&json!({
        "name":"nots",
        "variables":[{"name":"x","kind":"state","type":"bool","default":false}],
        "actions":[
            {"name":"a","pre":["!false"],"effects":[{"target":"x","value":"true"}]},
            {"name":"b","pre":["!(1 == 1)"],"effects":[{"target":"x","value":"true"}]}
        ],
        "horizon":2
    }));
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let exec = IncrementalExecutor::new(&prog);
    assert!(exec.check_action(&start, prog.find_action_by_label("a()").unwrap()).is_ok());
    assert!(exec.check_action(&start, prog.find_action_by_label("b()").unwrap()).is_err());
}

#[test]
fn double_negation_and_real_literals() {
    let prog = compile(&json!({
        "name":"realneg",
        "variables":[{"name":"x","kind":"state","type":"real","default":0.0}],
        "actions":[{"name":"a","pre":["--1.5 == 1.5"],"effects":[{"target":"x","value":"-0.5"}]}],
        "horizon":2
    }));
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let exec = IncrementalExecutor::new(&prog);
    let a = prog.find_action_by_label("a()").unwrap();
    assert!(exec.check_action(&start, a).is_ok());
    let o = exec.step(&start, a).unwrap();
    assert_eq!(o.next.get(0).as_f64().unwrap(), -0.5);
}
