use serde_json::{json, Value};
use spatial_ir::*;
use std::collections::BTreeMap;
use std::env;
use std::fs;

fn usage() -> ! {
    eprintln!("spatial-ir-cli <validate|info|simulate|import-usd|import-scenic> ...");
    std::process::exit(2);
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 { usage(); }
    match args[1].as_str() {
        "validate" => {
            let text = fs::read_to_string(&args[2]).expect("read world");
            match World::from_json(&text) {
                Ok(w) => {
                    let issues = validate_world(&w, false).expect("validate");
                    let errors = issues.iter().filter(|i| i.severity == Severity::Error).count();
                    println!("{}", json!({"valid": errors == 0, "errors": errors, "issues": issues.iter().map(|i| format!("{i}")).collect::<Vec<_>>()}));
                    if errors > 0 { std::process::exit(1); }
                }
                Err(e) => { eprintln!("schema error: {e}"); std::process::exit(1); }
            }
        }
        "info" => {
            let text = fs::read_to_string(&args[2]).expect("read world");
            let w = World::from_json(&text).expect("world json");
            let issues = validate_world(&w, false).unwrap_or_default();
            let types = validate::type_summary(&w);
            println!("{}", json!({
                "name": w.name, "ir_version": w.ir_version,
                "entities": w.entities.len(), "mechanisms": w.mechanisms.len(),
                "issues": issues.iter().map(|i| format!("{i}")).collect::<Vec<_>>(),
                "types": types,
                "missing_information": missing_information(&w),
            }));
        }
        "simulate" => {
            let text = fs::read_to_string(&args[2]).expect("read world");
            let w = World::from_json(&text).expect("world json");
            let mut dt = w.backend.dt;
            let mut steps: usize = 1;
            let mut opts = SimOptions::default();
            let mut actions: Vec<(usize, ActionRequest)> = Vec::new();
            let mut out_path: Option<String> = None;
            let mut i = 3;
            while i < args.len() {
                match args[i].as_str() {
                    "--dt" => { dt = args[i + 1].parse().unwrap(); i += 2; }
                    "--steps" => { steps = args[i + 1].parse().unwrap(); i += 2; }
                    "--param" => {
                        let (k, v) = args[i + 1].split_once('=').expect("param name=value");
                        opts.parameter_overrides.insert(k.to_string(), v.parse().unwrap());
                        i += 2;
                    }
                    "--scalar" => {
                        let (k, v) = args[i + 1].split_once('=').expect("scalar name=value");
                        opts.scalar_overrides.insert(k.to_string(), v.parse().unwrap());
                        i += 2;
                    }
                    "--seed" => { opts.seed = args[i + 1].parse().unwrap(); i += 2; }
                    "--action" => {
                        // step:id[:value]
                        let parts: Vec<&str> = args[i + 1].split(':').collect();
                        let step: usize = parts[0].parse().unwrap();
                        let id = parts[1].to_string();
                        let value = parts.get(2).and_then(|v| v.parse::<f64>().ok());
                        actions.push((step, ActionRequest { id, value, discrete: None }));
                        i += 2;
                    }
                    "--out" => { out_path = Some(args[i + 1].clone()); i += 2; }
                    other => { eprintln!("unknown arg {other}"); usage(); }
                }
            }
            let mut env = AgentEnv::from_world(w, &opts).expect("init");
            let mut frames = Vec::new();
            let mut traj_frames: Vec<FrameRecord> = Vec::new();
            let mut events = Vec::new();
            let mut event_records: Vec<EventRecord> = Vec::new();
            let mut rewards = Vec::new();
            let inv0 = env.program().evaluate_invariants(env.state()).expect("invariants");
            let guards0 = env.program().evaluate_guard_values(env.state()).expect("guards");
            traj_frames.push(FrameRecord { time: env.state().time, state: env.state().clone(), invariants: inv0.clone(), guard_values: guards0 });
            frames.push(json!({"time": env.state().time, "scalars": env.state().scalars, "entity_pos": env.state().entity_pos, "entity_vel": env.state().entity_vel, "discrete": env.state().discrete, "invariants": inv0}));
            for s in 0..steps {
                let reqs: Vec<ActionRequest> = actions.iter().filter(|(st, _)| *st == s).map(|(_, r)| r.clone()).collect();
                let outcome = env.step(&reqs, dt).expect("step");
                let fi = frames.len();
                for (t, id) in &outcome.events {
                    events.push(json!({"time": t, "mechanism": id}));
                    event_records.push(EventRecord { time: *t, mechanism_id: id.clone(), frame_index: Some(fi) });
                }
                if let Some(r) = outcome.reward { rewards.push(r); }
                let invs = env.program().evaluate_invariants(env.state()).expect("invariants");
                let guards = env.program().evaluate_guard_values(env.state()).expect("guards");
                traj_frames.push(FrameRecord { time: env.state().time, state: env.state().clone(), invariants: invs.clone(), guard_values: guards });
                frames.push(json!({"time": env.state().time, "scalars": env.state().scalars, "entity_pos": env.state().entity_pos, "entity_vel": env.state().entity_vel, "discrete": env.state().discrete, "invariants": invs}));
            }
            let traj = Trajectory { frames: traj_frames, events: event_records, method: env.world().backend.method.clone(), dt, substeps: env.world().backend.substeps };
            let consistency = monitor_core_trajectory(env.world(), env.program(), &traj, &MonitorConfig::default());
            let report = json!({"method": env.world().backend.method, "dt": dt, "steps": steps, "substeps": env.world().backend.substeps, "frames": frames, "events": events, "rewards": rewards, "constraints": env.evaluate_constraints().expect("constraints"), "consistency": consistency});
            let s = serde_json::to_string(&report).unwrap();
            if let Some(p) = &out_path { fs::write(p, &s).unwrap(); }
            println!("{}", serde_json::to_string(&json!({"steps": steps, "steps_done": steps, "events": events.len(), "final_time": env.state().time, "final_scalars": env.state().scalars, "out": out_path})).unwrap());
        }
        "import-usd" => {
            let text = fs::read_to_string(&args[2]).expect("read usda");
            match scene::import_usda(&text) {
                Ok((w, report)) => {
                    let mut out_world: Option<String> = None;
                    let mut out_report: Option<String> = None;
                    let mut i = 3;
                    while i < args.len() {
                        match args[i].as_str() {
                            "--world-out" => { out_world = Some(args[i + 1].clone()); i += 2; }
                            "--report-out" => { out_report = Some(args[i + 1].clone()); i += 2; }
                            _ => i += 1,
                        }
                    }
                    let wj = serde_json::to_string_pretty(&w).unwrap();
                    let rj = serde_json::to_string_pretty(&report).unwrap();
                    if let Some(p) = out_world { fs::write(p, &wj).unwrap(); }
                    if let Some(p) = out_report { fs::write(p, &rj).unwrap(); }
                    println!("{}", rj);
                }
                Err(e) => { eprintln!("usd import error: {e}"); std::process::exit(1); }
            }
        }
        "import-scenic" => {
            let text = fs::read_to_string(&args[2]).expect("read scenic");
            let mut seed: u64 = 0;
            let mut out_world: Option<String> = None;
            let mut out_report: Option<String> = None;
            let mut i = 3;
            while i < args.len() {
                match args[i].as_str() {
                    "--seed" => { seed = args[i + 1].parse().unwrap(); i += 2; }
                    "--world-out" => { out_world = Some(args[i + 1].clone()); i += 2; }
                    "--report-out" => { out_report = Some(args[i + 1].clone()); i += 2; }
                    _ => i += 1,
                }
            }
            match scene::import_scenic_subset(&text, seed) {
                Ok((w, report)) => {
                    let wj = serde_json::to_string_pretty(&w).unwrap();
                    let rj = serde_json::to_string_pretty(&report).unwrap();
                    if let Some(p) = out_world { fs::write(p, &wj).unwrap(); }
                    if let Some(p) = out_report { fs::write(p, &rj).unwrap(); }
                    println!("{}", rj);
                }
                Err(e) => { eprintln!("scenic import error: {e}"); std::process::exit(1); }
            }
        }
        _ => usage(),
    }
}
