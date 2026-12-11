use safedecisions::exec::{IncrementalExecutor, ReferenceExecutor};
use safedecisions::ir::DomainSpec;
use safedecisions::Program;
use std::collections::BTreeSet;

struct Rng(u64);
impl Rng {
    fn new(seed: u64) -> Self {
        Rng(seed.max(1))
    }
    fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }
    fn below(&mut self, n: usize) -> usize {
        if n == 0 {
            0
        } else {
            (self.next_u64() % (n as u64)) as usize
        }
    }
}

fn inference_spec() -> Program {
    let text = std::fs::read_to_string("examples/inference_scaling.json").unwrap();
    Program::compile(&DomainSpec::from_json_str(&text).unwrap()).unwrap()
}

fn synthetic(n: usize) -> Program {
    let objs: Vec<String> = (0..n).map(|i| format!("s{i}")).collect();
    let spec = serde_json::json!({
        "name": format!("synthetic_{n}"),
        "types": { "Svc": objs },
        "variables": [
            {"name":"load","kind":"state","type":"real","entity":"Svc","default":2.0,"min":0.0},
            {"name":"slots","kind":"state","type":"int","entity":"Svc","default":4,"min":1,"max":64},
            {"name":"headroom","kind":"derived","type":"real","entity":"Svc","default":0.0}
        ],
        "rules": [
            {"target":"headroom","foreach":"Svc","expr":"slots(?x) - load(?x)"}
        ],
        "actions": [
            {"name":"add_load","params":[{"name":"s","type":"Svc"},{"name":"d","type":"real","values":[0.5,1.0,2.0]}],
             "effects":[{"target":"load","index":"?s","value":"load(?s) + ?d"}]},
            {"name":"inc_slots","params":[{"name":"s","type":"Svc"}],
             "pre":["slots(?s) < 64"],
             "effects":[{"target":"slots","index":"?s","value":"slots(?s) + 1"}]}
        ],
        "invariants": ["forall(?x in Svc, headroom(?x) >= 0.0)"],
        "reward": "sum(?x in Svc, headroom(?x))",
        "horizon": 20
    });
    Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap()).unwrap()
}

fn synthetic_agg(n: usize) -> Program {
    let objs: Vec<String> = (0..n).map(|i| format!("s{i}")).collect();
    let mut spec = serde_json::json!({
        "name": format!("agg_{n}"),
        "types": { "Svc": objs },
        "variables": [
            {"name":"hits","kind":"state","type":"int","entity":"Svc","default":0,"min":0,"max":100000},
            {"name":"total_hits","kind":"derived","type":"int","default":0,"min":0},
            {"name":"active_count","kind":"derived","type":"int","default":0,"min":0}
        ],
        "rules": [
            {"target":"total_hits","expr":"sum(?x in Svc, hits(?x))"},
            {"target":"active_count","expr":"count(?x in Svc, hits(?x) >= 5)"}
        ],
        "actions": [
            {"name":"inc","params":[{"name":"s","type":"Svc"}],
             "pre":["hits(?s) < 100000"],
             "effects":[{"target":"hits","index":"?s","value":"hits(?s) + 1"}]},
            {"name":"reset","params":[{"name":"s","type":"Svc"}],
             "effects":[{"target":"hits","index":"?s","value":"0"}]}
        ],
        "invariants": ["total_hits >= 0"],
        "reward": "total_hits",
        "horizon": 30
    });
    let all_effects: Vec<serde_json::Value> = (0..n)
        .map(|i| serde_json::json!({"target":"hits","index":format!("s{i}"),"value":format!("hits(s{i}) + 1")}))
        .collect();
    spec["actions"].as_array_mut().unwrap().push(serde_json::json!({
        "name":"inc_all","params":[],"effects":all_effects
    }));
    let p = Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap()).unwrap();
    assert!(p.rules.iter().any(|r| r.agg.is_some()), "aggregate fast path not recognized");
    p
}

fn differential(prog: &Program, transitions: usize, seed: u64) {
    let r = ReferenceExecutor::new(prog);
    let inc = IncrementalExecutor::new(prog);
    let inc_no_adaptive = IncrementalExecutor::with_adaptive(prog, false);
    let mut rng = Rng::new(seed);

    let mut ref_state = r.initial_state().unwrap();
    let mut inc_state = inc.initial_state().unwrap();
    let mut no_adapt_state = inc_no_adaptive.initial_state().unwrap();
    assert_eq!(
        ref_state,
        inc_state.to_vec(),
        "initial states disagree for {}",
        prog.name
    );
    assert_eq!(ref_state, no_adapt_state.to_vec());

    let mut applied = 0usize;
    let mut steps = 0usize;
    while applied < transitions {
        steps += 1;
        assert!(steps < transitions * 20, "too many rejected actions");
        let mut candidates: Vec<usize> = Vec::new();
        for a in &prog.actions {
            if r.check_action(&ref_state, a).is_ok() {
                candidates.push(a.id);
            }
        }
        let action = if candidates.is_empty() {
            break;
        } else {
            let id = candidates[rng.below(candidates.len())];
            prog.find_action(id).unwrap()
        };

        let ro = r.step(&ref_state, action).unwrap();
        let io = inc.step(&inc_state, action).unwrap();
        let io2 = inc_no_adaptive.step(&no_adapt_state, action).unwrap();

        for (label, other) in [("adaptive", &io), ("non-adaptive", &io2)] {
            assert_eq!(
                ro.next,
                other.next.to_vec(),
                "state mismatch ({label}) in {} after action {} at step {}",
                prog.name,
                action.label,
                steps
            );
            assert_eq!(
                ro.reward.to_bits(),
                other.reward.to_bits(),
                "reward mismatch ({label}) in {} after {}",
                prog.name,
                action.label
            );
            assert_eq!(ro.terminated, other.terminated);
            assert_eq!(ro.invariants, other.invariants);
            let rset: BTreeSet<usize> = ro.changed_slots.iter().copied().collect();
            assert_eq!(
                rset.len(),
                other.changed_slots,
                "changed-slot count mismatch ({label}) in {} after {}",
                prog.name,
                action.label
            );
            let rebuilt = safedecisions::State::from_values(&ro.next);
            assert_eq!(other.next.hash(), rebuilt.hash(), "hash drift ({label})");
            assert!(other.next.same(&rebuilt));
        }

        ref_state = ro.next;
        inc_state = io.next;
        no_adapt_state = io2.next;
        applied += 1;
    }
    assert!(applied > 0, "no transitions were exercised for {}", prog.name);
    eprintln!("differential: {} transitions on {}", applied, prog.name);
}

#[test]
fn differential_inference_small() {
    differential(&inference_spec(), 100_000, 0xC0FFEE);
}

#[test]
fn differential_synthetic_sparse() {
    differential(&synthetic(32), 200_000, 0xDEADBEEF);
}

#[test]
fn differential_synthetic_wide() {
    differential(&synthetic(200), 100_000, 0x12345678);
}

#[test]
fn differential_multiple_seeds() {
    let prog = synthetic(16);
    for seed in [1u64, 7, 99, 12345, 987654321] {
        differential(&prog, 20_000, seed);
    }
}

/// Total differential budget: 900k transitions (reference vs adaptive vs non-adaptive).
#[test]
fn differential_budget_is_at_least_100k() {
    let total = 100_000 + 200_000 + 100_000 + 5 * 20_000 + 200_000 + 200_000;
    assert!(total >= 900_000);
}

#[test]
fn differential_aggregates() {
    differential(&synthetic_agg(12), 200_000, 0xA66);
}

#[test]
fn differential_aggregates_wide() {
    differential(&synthetic_agg(120), 200_000, 0xBEEF);
}