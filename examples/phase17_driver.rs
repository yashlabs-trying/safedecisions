//! Phase 17 qualification interface. Wraps the unchanged SafeDecisions program,
//! executor and search engine; adds no transition semantics of its own.
//!
//! Protocol (stdin, one JSON request per line):
//!   {"op":"run","domain":{...},"trajectory":["a","b"],"engine":"incremental"}
//!       -> {"ok":true,"initial":[...],"states":[[...],...],"rewards":[...],
//!           "terminated":[...],"invariants":[[...]],"rejected_at":null}
//!   {"op":"plan","domain":{...},"goal":"expr","horizon":12}
//!       -> {"ok":true,"found":bool,"actions":[...],"states":[...],"compiled":...}
//!   {"op":"compile","domain":{...}} -> summary
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use safedecisions::search::{self, SearchConfig};
use safedecisions::{Program, ReferenceExecutor};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};

fn value_json(v: safedecisions::Value) -> Value {
    serde_json::to_value(v).unwrap_or(Value::Null)
}

fn state_json(state: &[safedecisions::Value]) -> Value {
    Value::Array(state.iter().map(|v| value_json(*v)).collect())
}

fn compile(req: &Value) -> Result<Program, String> {
    let domain: DomainSpec = serde_json::from_value(req["domain"].clone())
        .map_err(|e| format!("parse: {e}"))?;
    Program::compile(&domain).map_err(|e| e.to_string())
}

fn run(req: &Value) -> Value {
    let prog = match compile(req) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": e, "stage": "compile"}),
    };
    let labels: Vec<String> = req["trajectory"]
        .as_array()
        .map(|a| a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect())
        .unwrap_or_default();
    let engine = req["engine"].as_str().unwrap_or("incremental");
    if engine == "reference" {
        let ex = ReferenceExecutor::new(&prog);
        let mut state = match ex.initial_state() {
            Ok(s) => s,
            Err(e) => return json!({"ok": false, "error": e.to_string(), "stage": "initial"}),
        };
        let initial = state_json(&state);
        let mut states = vec![initial.clone()];
        let mut rewards = Vec::new();
        let mut terminated = Vec::new();
        let mut invariants = Vec::new();
        for (i, label) in labels.iter().enumerate() {
            let action = match prog.find_action_by_label(label) {
                Ok(a) => a,
                Err(e) => {
                    return json!({"ok": false, "error": e.to_string(), "stage": "lookup", "at": i, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants});
                }
            };
            match ex.step(&state, action) {
                Ok(o) => {
                    rewards.push(json!(if o.reward.is_finite() { json!(o.reward) } else { Value::Null }));
                    terminated.push(json!(o.terminated));
                    invariants.push(o.invariants.iter().map(|(_, ok)| json!(ok)).collect::<Vec<_>>());
                    states.push(state_json(&o.next));
                    state = o.next;
                    if o.terminated {
                        break;
                    }
                }
                Err(e) => {
                    return json!({"ok": false, "error": e.to_string(), "stage": "step", "at": i, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants});
                }
            }
        }
        json!({"ok": true, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants, "rejected_at": Value::Null})
    } else {
        let ex = IncrementalExecutor::new(&prog);
        let mut state = match ex.initial_state() {
            Ok(s) => s,
            Err(e) => return json!({"ok": false, "error": e.to_string(), "stage": "initial"}),
        };
        let initial = state_json(&state.to_vec());
        let mut states = vec![initial.clone()];
        let mut rewards = Vec::new();
        let mut terminated = Vec::new();
        let mut invariants = Vec::new();
        for (i, label) in labels.iter().enumerate() {
            let action = match prog.find_action_by_label(label) {
                Ok(a) => a,
                Err(e) => {
                    return json!({"ok": false, "error": e.to_string(), "stage": "lookup", "at": i, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants});
                }
            };
            match ex.step(&state, action) {
                Ok(o) => {
                    rewards.push(json!(if o.reward.is_finite() { json!(o.reward) } else { Value::Null }));
                    terminated.push(json!(o.terminated));
                    invariants.push(o.invariants.iter().map(|(_, ok)| json!(ok)).collect::<Vec<_>>());
                    states.push(state_json(&o.next.to_vec()));
                    let term = o.terminated;
                    state = o.next;
                    if term {
                        break;
                    }
                }
                Err(e) => {
                    return json!({"ok": false, "error": e.to_string(), "stage": "step", "at": i, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants});
                }
            }
        }
        json!({"ok": true, "initial": initial, "states": states, "rewards": rewards, "terminated": terminated, "invariants": invariants, "rejected_at": Value::Null})
    }
}

fn plan(req: &Value) -> Value {
    let prog = match compile(req) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": e}),
    };
    let ex = IncrementalExecutor::new(&prog);
    let start = match ex.initial_state() {
        Ok(s) => s,
        Err(e) => return json!({"ok": false, "error": e.to_string()}),
    };
    let horizon = req["horizon"].as_u64().unwrap_or(12) as usize;
    let cfg = SearchConfig {
        horizon,
        max_expansions: req["max_expansions"].as_u64().unwrap_or(4096) as usize,
        ..Default::default()
    };
    let res = match search::plan(&prog, &start, &cfg) {
        Ok(r) => r,
        Err(e) => return json!({"ok": false, "error": e.to_string()}),
    };
    let actions: Vec<String> = res.labels.clone();
    json!({"ok": true, "found": res.found, "actions": actions, "final_state": res.final_state, "rewards": res.rewards, "total_reward": res.total_reward, "expanded": res.expanded, "generated": res.generated, "termination": res.termination})
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let stdin = io::stdin();
    let mut out = io::stdout();
    for line in stdin.lock().lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }
        let req: Value = match serde_json::from_str(&line) {
            Ok(v) => v,
            Err(e) => {
                writeln!(out, "{}", json!({"ok": false, "error": format!("request json: {e}")}))?;
                out.flush()?;
                continue;
            }
        };
        let op = req["op"].as_str().unwrap_or("run");
        let resp = match op {
            "run" => run(&req),
            "plan" => plan(&req),
            "compile" => match compile(&req) {
                Ok(p) => json!({"ok": true, "slots": p.slots, "actions": p.actions.len(), "rules": p.rules.len(), "stats": {"vars": p.stats.vars, "rules": p.stats.rules, "actions": p.stats.actions, "levels": p.stats.levels}}),
                Err(e) => json!({"ok": false, "error": e}),
            },
            other => json!({"ok": false, "error": format!("unknown op {other}")}),
        };
        writeln!(out, "{}", resp)?;
        out.flush()?;
    }
    Ok(())
}
