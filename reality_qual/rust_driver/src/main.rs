use safedecisions::ir::DomainSpec;
use safedecisions::session::Session;
use safedecisions::search::{self, SearchAlgorithm, SearchConfig};
use safedecisions::verify;
use safedecisions::{IncrementalExecutor, Program, ReferenceExecutor};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
use std::sync::atomic::AtomicBool;
use std::time::{Duration, Instant};

fn err_text(e: &safedecisions::EngineError) -> String {
    e.to_string()
}

fn value_json(v: safedecisions::Value) -> Value {
    serde_json::to_value(v).unwrap_or(Value::Null)
}

fn state_json(state: &[safedecisions::Value]) -> Value {
    Value::Array(state.iter().map(|v| value_json(*v)).collect())
}

fn step_json(
    next: &[safedecisions::Value],
    reward: f64,
    terminated: bool,
    invariants: &[(String, bool)],
) -> Value {
    json!({
        "state": state_json(next),
        "reward": if reward.is_finite() { json!(reward) } else { Value::Null },
        "terminated": terminated,
        "invariants": invariants.iter().map(|(n, ok)| json!([n, ok])).collect::<Vec<_>>(),
    })
}

fn run(req: &Value) -> Value {
    let domain: DomainSpec = match serde_json::from_value(req["domain"].clone()) {
        Ok(d) => d,
        Err(e) => return json!({"ok": false, "error": format!("parse: {e}"), "stage": "parse"}),
    };
    let prog = match Program::compile(&domain) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "compile"}),
    };
    let labels: Vec<String> = req["trajectory"]
        .as_array()
        .map(|a| a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect())
        .unwrap_or_default();
    let engine = req["engine"].as_str().unwrap_or("incremental");
    match engine {
        "reference" => {
            let ex = ReferenceExecutor::new(&prog);
            let mut state = match ex.initial_state() {
                Ok(s) => s,
                Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "initial"}),
            };
            let initial = state_json(&state);
            let mut steps = Vec::new();
            for (i, label) in labels.iter().enumerate() {
                let action = match prog.find_action_by_label(label) {
                    Ok(a) => a,
                    Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "lookup", "at": i, "initial": initial, "steps": steps}),
                };
                match ex.step(&state, action) {
                    Ok(o) => {
                        steps.push(step_json(&o.next, o.reward, o.terminated, &o.invariants));
                        state = o.next;
                        if *steps.last().unwrap().get("terminated").unwrap() == Value::Bool(true) {
                            break;
                        }
                    }
                    Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "step", "at": i, "initial": initial, "steps": steps}),
                }
            }
            json!({"ok": true, "initial": initial, "steps": steps, "final": state_json(&state)})
        }
        "incremental" => {
            let ex = IncrementalExecutor::new(&prog);
            let mut state = match ex.initial_state() {
                Ok(s) => s,
                Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "initial"}),
            };
            let initial = state_json(&state.to_vec());
            let mut steps = Vec::new();
            for (i, label) in labels.iter().enumerate() {
                let action = match prog.find_action_by_label(label) {
                    Ok(a) => a,
                    Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "lookup", "at": i, "initial": initial, "steps": steps}),
                };
                match ex.step(&state, action) {
                    Ok(o) => {
                        let term = o.terminated;
                        steps.push(json!({
                            "state": state_json(&o.next.to_vec()),
                            "reward": if o.reward.is_finite() { json!(o.reward) } else { Value::Null },
                            "terminated": term,
                            "invariants": o.invariants.iter().map(|(n, ok)| json!([n, ok])).collect::<Vec<_>>(),
                            "changed_slots": o.changed_slots,
                            "rules_evaluated": o.rules_evaluated,
                            "rule_slots_evaluated": o.rule_slots_evaluated,
                            "hash": format!("{:016x}", o.next.hash()),
                        }));
                        state = o.next;
                        if term { break; }
                    }
                    Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "step", "at": i, "initial": initial, "steps": steps}),
                }
            }
            let initial_hash = IncrementalExecutor::new(&prog).initial_state().map(|s| s.hash()).unwrap_or(0);
            json!({"ok": true, "initial": initial, "steps": steps, "final": state_json(&state.to_vec()), "initial_hash": format!("{:016x}", initial_hash)})
        }
        other => json!({"ok": false, "error": format!("unknown engine {other}"), "stage": "request"}),
    }
}

fn branch(req: &Value) -> Value {
    let domain: DomainSpec = match serde_json::from_value(req["domain"].clone()) {
        Ok(d) => d,
        Err(e) => return json!({"ok": false, "error": format!("parse: {e}"), "stage": "parse"}),
    };
    let prog = match Program::compile(&domain) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "compile"}),
    };
    let prefix: Vec<String> = req["prefix"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect()).unwrap_or_default();
    let alts: Vec<Vec<String>> = req["alternatives"].as_array().map(|a| a.iter().map(|x| x.as_array().map(|b| b.iter().filter_map(|y| y.as_str().map(str::to_string)).collect()).unwrap_or_default()).collect()).unwrap_or_default();
    let cancel = AtomicBool::new(false);
    let deadline = Instant::now() + Duration::from_secs(10);
    let mut s = match Session::new(&prog, 100000, deadline, &cancel) {
        Ok(s) => s,
        Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "session"}),
    };
    let initial = state_json(&s.observe().to_vec());
    let mut psteps = Vec::new();
    for (i, label) in prefix.iter().enumerate() {
        let a = match prog.find_action_by_label(label) { Ok(a) => a, Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "prefix_lookup", "at": i}) };
        match s.step(a.id) {
            Ok(p) => psteps.push(json!({"before": format!("{:016x}", p.before), "after": format!("{:016x}", p.after), "reward": p.reward, "terminated": p.terminated, "goal": p.goal, "invariants": p.invariants.iter().map(|(n, ok)| json!([n, ok])).collect::<Vec<_>>(), "state": state_json(&s.observe().to_vec())})),
            Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "prefix_step", "at": i, "steps": psteps}),
        }
    }
    let root_before = state_json(&s.observe().to_vec());
    let mut branches = Vec::new();
    for (bi, alt) in alts.iter().enumerate() {
        let mut b = match s.fork() { Ok(b) => b, Err(e) => { branches.push(json!({"ok": false, "error": err_text(&e), "stage": "fork", "at": bi})); continue; } };
        let mut bsteps = Vec::new();
        let mut failure = None;
        for (i, label) in alt.iter().enumerate() {
            let a = match prog.find_action_by_label(label) { Ok(a) => a, Err(e) => { failure = Some(json!({"ok": false, "error": err_text(&e), "stage": "alt_lookup", "at": i, "steps": bsteps})); break; } };
            match b.step(a.id) {
                Ok(p) => bsteps.push(json!({"before": format!("{:016x}", p.before), "after": format!("{:016x}", p.after), "reward": p.reward, "terminated": p.terminated, "goal": p.goal, "invariants": p.invariants.iter().map(|(n, ok)| json!([n, ok])).collect::<Vec<_>>(), "state": state_json(&b.observe().to_vec())})),
                Err(e) => { failure = Some(json!({"ok": false, "error": err_text(&e), "stage": "alt_step", "at": i, "steps": bsteps})); break; }
            }
        }
        if let Some(f) = failure { branches.push(f); } else { branches.push(json!({"ok": true, "final": state_json(&b.observe().to_vec()), "steps": bsteps})); }
    }
    let root_after = state_json(&s.observe().to_vec());
    json!({"ok": true, "initial": initial, "prefix": psteps, "root_before_fork": root_before, "root_after_forks": root_after, "alternatives": branches})
}


fn verify_op(req: &Value) -> Value {
    let domain: DomainSpec = match serde_json::from_value(req["domain"].clone()) {
        Ok(d) => d,
        Err(e) => return json!({"ok": false, "error": format!("parse: {e}"), "stage": "parse"}),
    };
    let prog = match Program::compile(&domain) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "compile"}),
    };
    let labels: Vec<String> = req["trajectory"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect()).unwrap_or_default();
    let mut ids = Vec::new();
    for (i, l) in labels.iter().enumerate() {
        match prog.find_action_by_label(l) {
            Ok(a) => ids.push(a.id),
            Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "lookup", "at": i}),
        }
    }
    let ex = IncrementalExecutor::new(&prog);
    let start = match ex.initial_state() { Ok(s) => s, Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "initial"}) };
    match verify::check_plan(&prog, &start, &ids) {
        Ok(v) => json!({"ok": true, "verdict": v.kind.as_str(), "reason": v.reason, "scope": v.scope,
            "counterexample": v.counterexample.iter().map(|c| json!({"step": c.step, "action": c.action, "violations": c.violations, "reward": c.reward})).collect::<Vec<_>>(),
            "states_explored": v.stats.states_explored, "transitions": v.stats.transitions, "elapsed_ms": v.stats.elapsed_ms}),
        Err(e) => json!({"ok": false, "error": err_text(&e), "stage": "verify"}),
    }
}

fn plan_op(req: &Value) -> Value {
    let domain: DomainSpec = match serde_json::from_value(req["domain"].clone()) {
        Ok(d) => d,
        Err(e) => return json!({"ok": false, "error": format!("parse: {e}"), "stage": "parse"}),
    };
    let prog = match Program::compile(&domain) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "compile"}),
    };
    let ex = IncrementalExecutor::new(&prog);
    let start = match ex.initial_state() { Ok(s) => s, Err(e) => return json!({"ok": false, "error": err_text(&e), "stage": "initial"}) };
    let algo = req["algorithm"].as_str().and_then(SearchAlgorithm::parse).unwrap_or(SearchAlgorithm::Bfs);
    let cfg = SearchConfig {
        algorithm: algo,
        horizon: req["horizon"].as_u64().unwrap_or(prog.horizon.max(1) as u64) as usize,
        max_expansions: req["budget"].as_u64().unwrap_or(100000) as usize,
        beam_width: req["beam"].as_u64().unwrap_or(32) as usize,
        seed: req["seed"].as_u64().unwrap_or(1),
        goal: req["goal"].as_str().map(|s| s.to_string()),
        avoid_unsafe: req["allow_unsafe"].as_bool().map(|b| !b).unwrap_or(true),
    };
    match search::plan(&prog, &start, &cfg) {
        Ok(p) => json!({"ok": true, "found": p.found, "actions": p.labels, "action_ids": p.actions, "depth": p.depth, "total_reward": p.total_reward, "expanded": p.expanded, "generated": p.generated,
            "termination": p.termination, "rewards": p.rewards, "complete": p.complete, "unsafe_successors": p.unsafe_successors}),
        Err(e) => json!({"ok": false, "error": err_text(&e), "stage": "plan"}),
    }
}

fn main() {
    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        let req: Value = match serde_json::from_str(&line) { Ok(v) => v, Err(e) => { let _ = writeln!(out, "{}", json!({"ok": false, "error": format!("request json: {e}")})); let _ = out.flush(); continue; } };
        let res = match req["op"].as_str().unwrap_or("run") {
            "run" => run(&req),
            "branch" => branch(&req),
            "verify" => verify_op(&req),
            "plan" => plan_op(&req),
            other => json!({"ok": false, "error": format!("unknown op {other}")}),
        };
        let _ = writeln!(out, "{}", res);
        let _ = out.flush();
    }
}
