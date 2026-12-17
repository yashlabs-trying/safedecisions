//! Persistent local bridge around the unmodified SafeDecisions engine for the
//! Phase 33 warehouse experiment. It adds no transition semantics: every
//! transition is performed by IncrementalExecutor, snapshots by State::fork,
//! verification by verify::check_action/check_plan, and planning by search::plan.
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use safedecisions::search::{self, SearchConfig, SearchAlgorithm};
use safedecisions::{verify, EngineError, Program, State};
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
use std::path::Path;
use std::time::Instant;

struct Server {
    prog: &'static Program,
    exec: IncrementalExecutor<'static>,
    state: State,
    steps: usize,
    snapshots: usize,
}

fn state_map(prog: &Program, state: &State) -> Value {
    let v = state.to_vec();
    let m = prog.state_to_map(&v);
    serde_json::to_value(m).unwrap_or(Value::Null)
}

fn verdict_json(v: &verify::Verdict) -> Value {
    json!({
        "verdict": v.kind.as_str(),
        "scope": v.scope,
        "reason": v.reason,
        "counterexample": v.counterexample.iter().map(|c| json!({
            "step": c.step, "action": c.action, "reward": c.reward,
            "state_hash": format!("{:016x}", c.state_hash), "violations": c.violations,
        })).collect::<Vec<_>>(),
        "stats": {
            "states_explored": v.stats.states_explored,
            "transitions": v.stats.transitions,
            "unsafe_successors": v.stats.unsafe_successors,
            "complete": v.stats.complete,
            "depth_reached": v.stats.depth_reached,
            "elapsed_ms": v.stats.elapsed_ms,
        }
    })
}

fn err_json(e: &EngineError) -> Value {
    let kind = match e {
        EngineError::ActionRejected { .. } => "ActionRejected",
        EngineError::InvariantViolation { .. } => "InvariantViolation",
        EngineError::Budget(_) => "Budget",
        EngineError::Parse(_) => "Parse",
        EngineError::Type(_) => "Type",
        EngineError::Unsupported(_) => "Unsupported",
        EngineError::Eval(_) => "Eval",
        EngineError::Overflow(_) => "Overflow",
        EngineError::DivisionByZero(_) => "DivisionByZero",
        EngineError::Cycle(_) => "Cycle",
        EngineError::Io(_) => "Io",
        EngineError::Internal(_) => "Internal",
    };
    json!({"ok": false, "error": e.to_string(), "error_type": kind})
}

impl Server {
    fn load(req: &Value) -> Result<Value, String> {
        let path = req["spec_path"].as_str().ok_or("spec_path required")?;
        let spec = DomainSpec::load(Path::new(path)).map_err(|e| e.to_string())?;
        let compiled = Program::compile(&spec).map_err(|e| e.to_string())?;
        let summary = json!({
            "name": compiled.name,
            "version": compiled.version,
            "slots": compiled.slots,
            "ground_actions": compiled.stats.actions,
            "rules": compiled.stats.rules,
            "invariants": compiled.invariants.len(),
            "terminations": compiled.terminations.len(),
            "unmodeled": compiled.unmodeled,
            "has_unmodeled_action": compiled.has_unmodeled_action,
            "horizon": compiled.horizon,
        });
        let prog: &'static Program = Box::leak(Box::new(compiled));
        let exec = IncrementalExecutor::new(prog);
        let state = exec.initial_state().map_err(|e| e.to_string())?;
        let sm = state_map(prog, &state);
        let initial_invariants: Vec<(String, bool)> = Vec::new();
        let _ = initial_invariants;
        let server = Server { prog, exec, state, steps: 0, snapshots: 0 };
        // Store globally in a thread_local-ish static via Box leak; simpler: caller holds?
        Ok(json!({
            "ok": true, "summary": summary, "state": sm,
            "executor": {"adaptive": server.exec.adaptive, "direct": server.exec.direct}
        }))
    }
}

// Minimal global server because we process one episode per process invocation
// or reload by creating a fresh process. To keep compatibility with a line
// protocol, we use a static holder.
use std::sync::Mutex;
static SERVER: Mutex<Option<Server>> = Mutex::new(None);

fn handle(req: &Value) -> Value {
    let cmd = req["cmd"].as_str().unwrap_or("");
    if cmd == "load" {
        let path = match req["spec_path"].as_str() {
            Some(p) => p,
            None => return json!({"ok": false, "error": "spec_path required"}),
        };
        let spec = match DomainSpec::load(Path::new(path)) {
            Ok(s) => s,
            Err(e) => return json!({"ok": false, "error": e.to_string()}),
        };
        let compiled = match Program::compile(&spec) {
            Ok(p) => p,
            Err(e) => return json!({"ok": false, "error": e.to_string()}),
        };
        let summary = json!({
            "name": compiled.name, "version": compiled.version, "slots": compiled.slots,
            "ground_actions": compiled.stats.actions, "rules": compiled.stats.rules,
            "invariants": compiled.invariants.len(), "terminations": compiled.terminations.len(),
            "unmodeled": compiled.unmodeled, "has_unmodeled_action": compiled.has_unmodeled_action,
            "horizon": compiled.horizon,
        });
        let prog: &'static Program = Box::leak(Box::new(compiled));
        let exec = IncrementalExecutor::new(prog);
        let state = match exec.initial_state() {
            Ok(s) => s,
            Err(e) => return json!({"ok": false, "error": e.to_string()}),
        };
        let sm = state_map(prog, &state);
        let out = json!({
            "ok": true, "summary": summary, "state": sm,
            "executor": {"adaptive": exec.adaptive, "direct": exec.direct}
        });
        *SERVER.lock().unwrap() = Some(Server { prog, exec, state, steps: 0, snapshots: 0 });
        return out;
    }
    let mut guard = SERVER.lock().unwrap();
    let srv = match guard.as_mut() {
        Some(s) => s,
        None => return json!({"ok": false, "error": "no spec loaded"}),
    };
    match cmd {
        "reset" => {
            match srv.exec.initial_state() {
                Ok(st) => {
                    srv.state = st;
                    srv.steps = 0;
                    json!({"ok": true, "state": state_map(srv.prog, &srv.state)})
                }
                Err(e) => err_json(&e),
            }
        }
        "state" => json!({"ok": true, "state": state_map(srv.prog, &srv.state)}),
        "stats" => json!({
            "ok": true, "steps": srv.steps, "snapshots": srv.snapshots,
            "adaptive": srv.exec.adaptive, "direct": srv.exec.direct,
            "slots": srv.prog.slots, "ground_actions": srv.prog.actions.len(),
        }),
        "actions" => {
            match srv.exec.available_actions(&srv.state) {
                Ok(ids) => {
                    let labels: Vec<String> = ids.iter().map(|&i| srv.prog.find_action(i).map(|a| a.label.clone()).unwrap_or_default()).collect();
                    json!({"ok": true, "count": labels.len(), "labels": labels})
                }
                Err(e) => err_json(&e),
            }
        }
        "step" => {
            let label = match req["label"].as_str() { Some(l) => l, None => return json!({"ok": false, "error": "label required"}) };
            let action = match srv.prog.find_action_by_label(label) {
                Ok(a) => a,
                Err(e) => return json!({"ok": false, "error": e.to_string(), "error_type": "LookupError"}),
            };
            let snapshot = srv.state.fork();
            srv.snapshots += 1;
            let t0 = Instant::now();
            match srv.exec.step(&snapshot, action) {
                Ok(out) => {
                    srv.state = out.next;
                    srv.steps += 1;
                    let invs: Vec<Value> = out.invariants.iter().map(|(n, ok)| json!({"name": n, "holds": ok})).collect();
                    let goal_ok = match &srv.prog.goal {
                        Some(g) => srv.prog.eval_bool_read(g, &srv.state).ok(),
                        None => None,
                    };
                    json!({
                        "ok": true, "state": state_map(srv.prog, &srv.state),
                        "reward": out.reward, "terminated": out.terminated,
                        "invariants": invs, "changed_slots": out.changed_slots,
                        "rules_evaluated": out.rules_evaluated,
                        "rule_slots_evaluated": out.rule_slots_evaluated,
                        "goal_ok": goal_ok, "elapsed_us": t0.elapsed().as_secs_f64()*1e6,
                        "step": srv.steps,
                    })
                }
                Err(e) => err_json(&e),
            }
        }
        "preview" => {
            let label = match req["label"].as_str() { Some(l) => l, None => return json!({"ok": false, "error": "label required"}) };
            let action = match srv.prog.find_action_by_label(label) {
                Ok(a) => a,
                Err(e) => return json!({"ok": false, "error": e.to_string(), "error_type": "LookupError"}),
            };
            let v = match verify::check_action(srv.prog, &srv.state, action.id) {
                Ok(v) => v,
                Err(e) => return err_json(&e),
            };
            let mut out = json!({"ok": true, "verdict": verdict_json(&v)});
            match srv.exec.step(&srv.state, action) {
                Ok(step_out) => {
                    let goal_ok = match &srv.prog.goal {
                        Some(g) => srv.prog.eval_bool_read(g, &step_out.next).ok(),
                        None => None,
                    };
                    out["predicted"] = json!({
                        "accepted": true,
                        "state": state_map(srv.prog, &step_out.next),
                        "reward": step_out.reward, "terminated": step_out.terminated,
                        "invariants": step_out.invariants.iter().map(|(n, ok)| json!({"name": n, "holds": ok})).collect::<Vec<_>>(),
                        "goal_ok": goal_ok,
                    });
                }
                Err(e) => {
                    out["predicted"] = json!({"accepted": false, "error": e.to_string()});
                }
            }
            out
        }
        "verify_plan" => {
            let labels: Vec<String> = req["labels"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(|s| s.to_string())).collect()).unwrap_or_default();
            let ids: Result<Vec<usize>, _> = labels.iter().map(|l| srv.prog.find_action_by_label(l).map(|a| a.id)).collect();
            let ids = match ids { Ok(v) => v, Err(e) => return json!({"ok": false, "error": e.to_string()}) };
            match verify::check_plan(srv.prog, &srv.state, &ids) {
                Ok(v) => json!({"ok": true, "verdict": verdict_json(&v)}),
                Err(e) => err_json(&e),
            }
        }
        "plan" => {
            let goal = req["goal"].as_str().map(|s| s.to_string());
            let algo = req["algo"].as_str().and_then(SearchAlgorithm::parse).unwrap_or(SearchAlgorithm::Bfs);
            let horizon = req["horizon"].as_u64().map(|v| v as usize).unwrap_or(srv.prog.horizon.max(1) as usize);
            let budget = req["max_expansions"].as_u64().map(|v| v as usize).unwrap_or(100_000);
            let beam = req["beam_width"].as_u64().map(|v| v as usize).unwrap_or(32);
            let seed = req["seed"].as_u64().unwrap_or(1);
            let cfg = SearchConfig { algorithm: algo, horizon, max_expansions: budget, beam_width: beam, seed, goal, avoid_unsafe: true };
            match search::plan(srv.prog, &srv.state, &cfg) {
                Ok(res) => {
                    let v = verify::check_plan(srv.prog, &srv.state, &res.actions);
                    json!({
                        "ok": true, "found": res.found, "labels": res.labels,
                        "rewards": res.rewards, "total_reward": res.total_reward,
                        "depth": res.depth, "expanded": res.expanded, "generated": res.generated,
                        "complete": res.complete, "elapsed_ms": res.elapsed_ms,
                        "final_state": res.final_state,
                        "verification": v.as_ref().map(|x| verdict_json(x)).unwrap_or(Value::Null),
                    })
                }
                Err(e) => err_json(&e),
            }
        }
        _ => json!({"ok": false, "error": format!("unknown cmd {cmd}")}),
    }
}

fn main() {
    let stdin = io::stdin();
    let mut stdout = io::stdout();
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        let req: Value = match serde_json::from_str(&line) {
            Ok(v) => v,
            Err(e) => { let _ = writeln!(stdout, "{}", json!({"ok": false, "error": e.to_string()})); let _ = stdout.flush(); continue; }
        };
        let resp = handle(&req);
        let _ = writeln!(stdout, "{}", resp);
        let _ = stdout.flush();
    }
}
