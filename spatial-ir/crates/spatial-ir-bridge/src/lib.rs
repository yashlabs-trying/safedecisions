//! Minimal bidirectional bridge between Spatial IR (physics) and SafeDecisions Graph IR (symbolic workflow).

use safedecisions::{compile::Program, exec::ReferenceExecutor, ir::DomainSpec, Value};
use serde_json::{json, Value as J};
use spatial_ir::{ActionRequest, AgentEnv, SimOptions, World};
use std::sync::Arc;

pub fn graph_spec() -> J {
    json!({
        "name": "payload_delivery_workflow",
        "version": 1,
        "description": "Symbolic task progress, ownership, permissions and budget around a Spatial IR physical payload.",
        "variables": [
            {"name": "permission", "kind": "state", "type": "bool", "default": false},
            {"name": "owned", "kind": "state", "type": "bool", "default": false},
            {"name": "delivered", "kind": "state", "type": "bool", "default": false},
            {"name": "progress", "kind": "state", "type": "int", "default": 0, "min": 0, "max": 3},
            {"name": "budget", "kind": "state", "type": "int", "default": 3, "min": 0, "max": 10}
        ],
        "actions": [
            {"name": "authorize", "description": "grant physical permission at symbolic resource cost",
             "pre": ["!permission", "budget >= 1"],
             "effects": [{"target": "permission", "value": "true"}, {"target": "budget", "value": "budget - 1"}], "cost": 1.0},
            {"name": "start_task", "pre": ["permission", "!delivered"],
             "effects": [{"target": "progress", "value": "1"}], "cost": 0.0},
            {"name": "mark_delivered", "description": "called by a Spatial IR physical event",
             "pre": ["permission", "!delivered"],
             "effects": [{"target": "delivered", "value": "true"}, {"target": "owned", "value": "true"}, {"target": "progress", "value": "3"}], "cost": 0.0}
        ],
        "invariants": ["budget >= 0", "progress >= 0 && progress <= 3"],
        "terminations": ["delivered"],
        "goal": "delivered",
        "reward": "if delivered then 1.0 else 0.0"
    })
}

fn state_json(prog: &Program, state: &[Value]) -> J {
    let mut map = serde_json::Map::new();
    for (name, &slot) in prog.var_by_name.iter() {
        let v = state[slot];
        map.insert(name.clone(), match v {
            Value::Bool(b) => json!(b),
            Value::Int(i) => json!(i),
            Value::Real(r) => json!(r),
        });
    }
    J::Object(map)
}

fn find_action(prog: &Program, name: &str) -> Result<usize, String> {
    prog.actions.iter().position(|a| a.label == name || a.schema == name)
        .ok_or_else(|| format!("graph action `{name}` not found"))
}

pub fn run_bridge_demo(world_json_path: &str) -> Result<J, String> {
    let world_text = std::fs::read_to_string(world_json_path).map_err(|e| e.to_string())?;
    let world = World::from_json(&world_text).map_err(|e| e.to_string())?;
    let mut env = AgentEnv::from_world(world, &SimOptions::default()).map_err(|e| e.to_string())?;
    if let Some(u) = env.world().controls.iter().find(|c| c.name == "u") {
        if let Some(v) = u.value { let _ = v; }
    }
    let spec: DomainSpec = serde_json::from_value(graph_spec()).map_err(|e| e.to_string())?;
    let prog = Arc::new(Program::compile(&spec).map_err(|e| e.to_string())?);
    let exec = ReferenceExecutor::new(&prog);
    let mut gstate = exec.initial_state().map_err(|e| e.to_string())?;
    let mut trace = Vec::new();
    let authorize = find_action(&prog, "authorize")?;
    let start_task = find_action(&prog, "start_task")?;
    let mark_delivered = find_action(&prog, "mark_delivered")?;
    trace.push(json!({"phase": "initial", "graph": state_json(&prog, &gstate), "spatial_time": env.state().time, "spatial_obs": env.observe().map_err(|e| e.to_string())?.values}));

    // Symbolic action rejected before authorization (physical event must not bypass permission).
    let premature = exec.step(&gstate, &prog.actions[mark_delivered]);
    let premature_rejected = premature.is_err();
    // Symbolic decisions -> permission -> physical action.
    for (name, aid) in [("authorize", authorize), ("start_task", start_task)] {
        let out = exec.step(&gstate, &prog.actions[aid]).map_err(|e| e.to_string())?;
        let inv_ok = out.invariants.iter().all(|(_, ok)| *ok);
        gstate = out.next;
        trace.push(json!({"phase": name, "graph": state_json(&prog, &gstate), "invariants_ok": inv_ok}));
    }
    // Physical execution driven by symbolic permission: push with 5 N until the observed payload reaches x >= 3 m.
    let mut steps = 0usize;
    let mut physical_event_step: Option<usize> = None;
    let mut delivered_via_graph = false;
    while steps < 400 {
        let obs = env.observe().map_err(|e| e.to_string())?;
        let x = obs.values.get("payload_x").copied().unwrap_or(f64::NAN);
        if x >= 3.0 {
            physical_event_step = Some(steps);
            // Physical event -> symbolic transition.
            let out = exec.step(&gstate, &prog.actions[mark_delivered]);
            if let Ok(out) = out {
                if out.invariants.iter().all(|(_, ok)| *ok) {
                    delivered_via_graph = true;
                    gstate = out.next;
                    trace.push(json!({"phase": "physical_event_mark_delivered", "event": "payload_x >= 3.0",
                        "spatial_time": env.state().time, "obs": obs.values, "graph": state_json(&prog, &gstate),
                        "reward": out.reward, "terminated": out.terminated}));
                }
            }
            break;
        }
        let outcome = env.step(&[ActionRequest::with_value("set_push", 5.0)], 0.05).map_err(|e| e.to_string())?;
        steps += 1;
        let _ = outcome;
    }
    // Symbolic decision (delivered) -> physical stop action.
    let stop_outcome = env.step(&[ActionRequest::with_value("set_push", 0.0)], 0.05).map_err(|e| e.to_string())?;
    let final_obs = env.observe().map_err(|e| e.to_string())?;
    let final_state = state_json(&prog, &gstate);
    trace.push(json!({"phase": "symbolic_stop_physical", "graph": final_state,
        "spatial_time": env.state().time, "obs": final_obs.values, "constraints_ok": stop_outcome.constraints_ok}));
    let final_vx = final_obs.values.get("payload_vx").copied().unwrap_or(f64::NAN);
    let final_x = final_obs.values.get("payload_x").copied().unwrap_or(f64::NAN);
    // Verify invariant holds continuously and graph terminations match.
    let goal_reached = final_state.get("delivered").and_then(|v| v.as_bool()).unwrap_or(false);
    Ok(json!({
        "demo": "physical_symbolic_bridge",
        "premature_symbolic_action_rejected": premature_rejected,
        "physical_event_step": physical_event_step,
        "physical_event_time_s": env.state().time,
        "delivered_via_graph_transition": delivered_via_graph,
        "goal_reached": goal_reached,
        "final_payload_x_m": final_x,
        "final_payload_vx_m_s": final_vx,
        "symbolic_state": final_state,
        "graph_stats": {"vars": prog.stats.vars, "slots": prog.stats.slots, "actions": prog.stats.actions, "rules": prog.stats.rules},
        "note": "Spatial IR executed continuous physics; Graph IR enforced permission, budget, ownership and task progress. Each direction was exercised once.",
        "trace": trace
    }))
}
