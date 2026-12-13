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
            for old in [0,1] {
                let mut vars = vec![
                    json!({"name":"pad","type":"int","entity":"E"}),
                    json!({"name":"x","type":"int","entity":"E","default":old,"min":0,"max":1})
                ];
                if reverse { vars.reverse(); }
                vars.push(json!({"name":"total","type":"int","kind":"derived"}));
                let p = compile(json!({"name":"probe","types":{"E":["a","b","c","d"]},
                    "variables":vars,"rules":[{"target":"total","expr":kind}],
                    "actions":[{"name":"flip","effects":[{"target":"x","index":"b","value":"1-x(b)"}]}],
                    "reward":"total","invariants":[if old==0 {"total==0"} else {"total==4"}],
                    "terminations":["total==1 || total==3"]}));
                let r = ReferenceExecutor::new(&p);
                let expected = r.step(&r.initial_state().unwrap(),&p.actions[0]).unwrap();
                for adaptive in [false,true] {
                    let e = IncrementalExecutor::with_adaptive(&p,adaptive);
                    let s = e.initial_state().unwrap();
                    let out = e.step(&s,&p.actions[0]).unwrap();
                    let verdict = verify::check_action(&p,&s,0).unwrap();
                    if out.next.to_vec()!=expected.next || out.reward!=expected.reward ||
                       out.invariants!=expected.invariants || out.terminated!=expected.terminated ||
                       verdict.kind.as_str()!="UNSAFE" {
                        mismatches+=1;
                        println!("{kind} reverse={reverse} adaptive={adaptive} expected={expected:?} actual={out:?} verdict={:?}",verdict.kind);
                    }
                }
            }
        }
    }
    assert_eq!(mismatches,0);
}

#[test]
fn prefix_overflow() {
    let p=compile(json!({"name":"overflow","types":{"E":["a","b","c","d"]},
        "variables":[{"name":"x","type":"int","entity":"E"},{"name":"total","type":"int","kind":"derived"}],
        "rules":[{"target":"total","expr":"sum(?i in E,x(?i))"}],
        "actions":[{"name":"set","effects":[{"target":"x","index":"a","value":"9223372036854775807"},
          {"target":"x","index":"c","value":"-1"}]},
          {"name":"inc","effects":[{"target":"x","index":"b","value":"1"}]}]}));
    let r=ReferenceExecutor::new(&p);
    let s=r.step(&r.initial_state().unwrap(),&p.actions[0]).unwrap().next;
    assert!(r.step(&s,&p.actions[1]).is_err());
    for adaptive in [false,true] {
        let e=IncrementalExecutor::with_adaptive(&p,adaptive);
        let s=e.step(&e.initial_state().unwrap(),&p.actions[0]).unwrap().next;
        assert!(e.step(&s,&p.actions[1]).is_err());
    }
}

#[test]
fn self_dependency() {
    let spec=DomainSpec::from_json_str(r#"{"name":"self","variables":[{"name":"x","type":"int","kind":"derived"}],"rules":[{"target":"x","expr":"x+1"}]}"#).unwrap();
    assert!(Program::compile(&spec).is_err());
}

#[test]
fn reversed_chain_and_mixed_dependencies() {
    let p=compile(json!({"name":"chain","types":{"E":["a","b","c","d"]},
        "variables":[{"name":"x","type":"int","entity":"E"},{"name":"y","kind":"derived","type":"int","entity":"E"},
        {"name":"z","kind":"derived","type":"int","entity":"E"},{"name":"g","type":"int"}],
        "rules":[{"target":"z","foreach":"E","expr":"y(?x)+g"},{"target":"y","foreach":"E","expr":"x(?x)+1"}],
        "actions":[{"name":"step","effects":[{"target":"x","index":"b","value":"x(b)+1"}]},
        {"name":"global","effects":[{"target":"g","value":"g+1"}]}]}));
    let r=ReferenceExecutor::new(&p);
    let mut expected=r.initial_state().unwrap();
    assert_eq!(expected[8].as_int().unwrap(),1);
    let e=IncrementalExecutor::new(&p);
    let mut state=e.initial_state().unwrap();
    for i in 0..30 {
        let a=&p.actions[i%2];
        expected=r.step(&expected,a).unwrap().next;
        state=e.step(&state,a).unwrap().next;
        assert_eq!(state.to_vec(),expected);
    }
}
