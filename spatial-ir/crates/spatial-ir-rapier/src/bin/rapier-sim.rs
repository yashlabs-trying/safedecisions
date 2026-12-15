use serde_json::json;
use spatial_ir::SimOptions;
use spatial_ir_rapier::RapierBackend;
use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 4 { eprintln!("rapier-sim <world.json> <steps> <dt> [--out file] [--param k=v] [--action step:id[:val]] [--ids a,b]"); std::process::exit(2); }
    let text = fs::read_to_string(&args[1]).expect("read");
    let steps: usize = args[2].parse().expect("steps");
    let dt: f64 = args[3].parse().expect("dt");
    let mut opts = SimOptions::default();
    let mut out: Option<String> = None;
    let mut actions: Vec<(usize, spatial_ir::ActionRequest)> = Vec::new();
    let mut ids: Option<Vec<String>> = None;
    let mut i = 4;
    while i < args.len() {
        match args[i].as_str() {
            "--out" => { out = Some(args[i + 1].clone()); i += 2; }
            "--param" => { let (k, v) = args[i + 1].split_once('=').unwrap(); opts.parameter_overrides.insert(k.into(), v.parse().unwrap()); i += 2; }
            "--seed" => { opts.seed = args[i + 1].parse().unwrap(); i += 2; }
            "--action" => {
                let parts: Vec<&str> = args[i + 1].split(':').collect();
                let step: usize = parts[0].parse().unwrap();
                let id = parts[1].to_string();
                let value = parts.get(2).and_then(|v| v.parse::<f64>().ok());
                actions.push((step, spatial_ir::ActionRequest { id, value, discrete: None }));
                i += 2;
            }
            "--ids" => { ids = Some(args[i + 1].split(',').map(|s| s.to_string()).collect()); i += 2; }
            _ => i += 1,
        }
    }
    let mut b = RapierBackend::from_json(&text, &opts).expect("init");
    let all_ids: Vec<String> = match ids { Some(v) => v, None => b.body_handles().keys().cloned().collect() };
    let snapshot_state = |b: &RapierBackend| -> serde_json::Value {
        let mut bodies = serde_json::Map::new();
        for id in &all_ids {
            // static entities have handles too; record all.
            let pos = b.entity_position(id).map(|p| [p.x, p.y, p.z]);
            let vel = b.entity_linear_velocity(id).map(|v| [v.x, v.y, v.z]);
            let ang = b.entity_angular_velocity(id).map(|v| [v.x, v.y, v.z]);
            let ori = b.entity_orientation(id);
            bodies.insert(id.clone(), json!({"pos": pos, "vel": vel, "angvel": ang, "orientation": ori}));
        }
        json!({"time": b.time(), "bodies": bodies, "contacts": b.contact_count(), "penetration": b.max_penetration()})
    };
    let mut frames = vec![snapshot_state(&b)];
    let mut events = Vec::new();
    for s in 0..steps {
        let reqs: Vec<spatial_ir::ActionRequest> = actions.iter().filter(|(st, _)| *st == s).map(|(_, r)| r.clone()).collect();
        let outcome = b.step(&reqs, dt).expect("step");
        for (t, id) in outcome.events {
            if !id.starts_with("contact_active") { events.push(json!({"time": t, "event": id})); }
            else {
                // record contact onset only when count changes from 0 to >0
                if events.last().map(|e: &serde_json::Value| e.get("event").and_then(|v| v.as_str()).map(|s| !s.starts_with("contact_active")).unwrap_or(true)).unwrap_or(true) {
                    events.push(json!({"time": t, "event": id}));
                }
            }
        }
        frames.push(snapshot_state(&b));
    }
    let constraints = b.evaluate_constraints().expect("constraints");
    let report = json!({"kind": "rapier", "dt": dt, "steps": steps, "frames": frames, "events": events, "constraints": constraints, "observations": b.observe().ok()});
    let s = serde_json::to_string(&report).unwrap();
    if let Some(p) = out { fs::write(p, &s).unwrap(); } else { println!("{}", s); }
}
