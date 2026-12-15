use serde_json::{json, Value};
use spatial_ir::*;
use std::env;
use std::fs;
use std::sync::Arc;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 { eprintln!("core-bench <world.json> [steps]"); std::process::exit(2); }
    let text = fs::read_to_string(&args[1]).expect("read");
    let steps: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(10_000);
    let t0 = Instant::now();
    let world = World::from_json(&text).expect("parse");
    let parse_ns = t0.elapsed().as_nanos() as f64;
    let t1 = Instant::now();
    let issues = validate_world(&world, false).expect("validate");
    let validate_ns = t1.elapsed().as_nanos() as f64;
    let errors = issues.iter().filter(|i| i.severity == Severity::Error).count();
    let t2 = Instant::now();
    let program = Arc::new(CoreProgram::compile(Arc::new(world.clone())).expect("compile"));
    let compile_ns = t2.elapsed().as_nanos() as f64;
    let t3 = Instant::now();
    let initial = program.initial_state(&SimOptions::default()).expect("init");
    let init_ns = t3.elapsed().as_nanos() as f64;
    let dt = world.backend.dt;
    let t4 = Instant::now();
    let mut state = initial.clone();
    let mut events = Vec::new();
    for _ in 0..steps { state = program.step(&state, dt, &mut events).expect("step"); }
    let sim_s = t4.elapsed().as_secs_f64();
    // Build trajectory with invariants and run consistency monitor to measure validation overhead.
    let t5 = Instant::now();
    let mut frames = Vec::with_capacity(steps + 1);
    let mut s = initial.clone();
    frames.push(FrameRecord { time: s.time, state: s.clone(), invariants: program.evaluate_invariants(&s).unwrap_or_default(), guard_values: Default::default() });
    for _ in 0..steps {
        s = program.step(&s, dt, &mut events).expect("step2");
        frames.push(FrameRecord { time: s.time, state: s.clone(), invariants: program.evaluate_invariants(&s).unwrap_or_default(), guard_values: Default::default() });
    }
    let traj_build_s = t5.elapsed().as_secs_f64();
    let t6 = Instant::now();
    let traj = Trajectory { frames, events, method: world.backend.method.clone(), dt, substeps: world.backend.substeps };
    let report = monitor_core_trajectory(&world, &program, &traj, &MonitorConfig::default());
    let monitor_s = t6.elapsed().as_secs_f64();
    let out = json!({
        "world": world.name, "steps": steps, "dt": dt, "substeps": world.backend.substeps,
        "parse_us": parse_ns / 1000.0, "validate_us": validate_ns / 1000.0, "validation_errors": errors,
        "compile_us": compile_ns / 1000.0, "init_us": init_ns / 1000.0,
        "sim_s": sim_s, "steps_per_sec": steps as f64 / sim_s,
        "decision_steps_per_sec": steps as f64 / sim_s,
        "traj_build_s": traj_build_s, "monitor_s": monitor_s,
        "validation_overhead_ratio": monitor_s / sim_s.max(1e-12),
        "monitor_violations": report.violations.len(),
        "final_scalars": state.scalars,
    });
    println!("{}", serde_json::to_string(&out).unwrap());
    let _ = Value::Null;
}
