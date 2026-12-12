use safedecisions::{assign, ir::DomainSpec, SearchConfig};
use serde_json::json;

#[test]
fn matching_requires_exact_semantics() {
    let input = json!({
        "name":"one", "types":{"W":["w0"],"S":["s3"]},
        "variables":[{"name":"assigned","type":"bool","entity":"W"},
                     {"name":"used","type":"bool","entity":"S"}],
        "actions":[{"name":"assign_w0_s3","pre":["!assigned(w0)","!used(s3)"],
                    "effects":[{"target":"assigned","index":"w0","value":"true"},
                               {"target":"used","index":"s3","value":"true"}]}],
        "goal":"forall(?w in W, assigned(?w))"
    });
    let spec: DomainSpec = serde_json::from_value(input.clone()).unwrap();
    let mut cfg = SearchConfig::default();
    assert_eq!(
        assign::select(&spec, &cfg).unwrap().unwrap().actions,
        vec![0]
    );
    for (path, value) in [
        ("/actions/0/name", json!("assign_w999999999_s3")),
        ("/actions/0/effects/0/value", json!("false")),
        (
            "/actions/0/pre",
            json!(["!assigned(w0)", "!used(s3)", "assigned(w1)"]),
        ),
        ("/variables/1/entity", json!("W")),
        ("/goal", json!("false")),
    ] {
        let mut changed = input.clone();
        *changed.pointer_mut(path).unwrap() = value;
        let candidate = serde_json::from_value(changed).unwrap();
        assert!(
            assign::select(&candidate, &cfg).unwrap().is_none(),
            "{path}"
        );
    }
    for extra in [
        json!({"requires":["false"]}),
        json!({"cost":2}),
        json!({"unmodeled":true}),
    ] {
        let mut changed = input.clone();
        changed["actions"][0]
            .as_object_mut()
            .unwrap()
            .extend(extra.as_object().unwrap().clone());
        let candidate = serde_json::from_value(changed).unwrap();
        assert!(assign::select(&candidate, &cfg).unwrap().is_none());
    }
    cfg.goal = Some("false".into());
    assert!(assign::select(&spec, &cfg).unwrap().is_none());
}
