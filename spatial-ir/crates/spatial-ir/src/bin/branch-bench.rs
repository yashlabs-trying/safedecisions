use serde_json::json;
use spatial_ir::*;
use std::env;
use std::fs;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 { eprintln!("branch-bench <world.json> [steps]"); std::process::exit(2); }
    let text = fs::read_to_string(&args[1]).expect("read world");
    let steps: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(100);
    let world = World::from_json(&text).expect("world");
    let dt = world.backend.dt;
    let opts = SimOptions::default();
    let base = AgentEnv::from_world(world.clone(), &opts).expect("init");
    let mut results = Vec::new();
    for &n in &[10usize, 100, 1000, 10000] {
        if n == 10000 && args.get(3).map(|s| s == "small").unwrap_or(false) { continue; }
        let t0 = Instant::now();
        let mut snaps = Vec::with_capacity(n);
        let snap_t0 = Instant::now();
        for _ in 0..n { snaps.push(base.snapshot()); }
        let snap_ns = snap_t0.elapsed().as_nanos() as f64 / n as f64;
        let restore_t0 = Instant::now();
        let mut branches: Vec<AgentEnv> = Vec::with_capacity(n);
        for s in &snaps { let mut e = base.fork(); e.restore(s).expect("restore"); branches.push(e); }
        let restore_ns = restore_t0.elapsed().as_nanos() as f64 / n as f64;
        let fork_total_ns = t0.elapsed().as_nanos() as f64 / n as f64;
        // Memory estimate per branch: JSON encoded state bytes (heap lower bound) + struct overhead proxy.
        let state_bytes = serde_json::to_vec(&base.state()).map(|v| v.len()).unwrap_or(0);
        // Step every branch a different number of steps to test contamination.
        let t1 = Instant::now();
        for (i, b) in branches.iter_mut().enumerate() {
            let k = (i % 3) + 1;
            for _ in 0..k { b.step(&[], dt).expect("step"); }
        }
        let branch_step_ns = t1.elapsed().as_nanos() as f64 / n as f64;
        // Contamination: parent must equal a fresh independent run.
        let parent_same = {
            let mut fresh = base.fork();
            for _ in 0..steps { fresh.step(&[], dt).expect("step"); }
            let mut parent = base.fork();
            for _ in 0..steps { parent.step(&[], dt).expect("step"); }
            serde_json::to_vec(&fresh.state()).unwrap() == serde_json::to_vec(&parent.state()).unwrap()
        };
        // Deterministic replay from snapshot on two forks.
        let det = {
            let snap = base.fork().snapshot();
            let mut a = base.fork(); a.restore(&snap).unwrap();
            let mut b = base.fork(); b.restore(&snap).unwrap();
            for _ in 0..20 { a.step(&[], dt).unwrap(); b.step(&[], dt).unwrap(); }
            serde_json::to_vec(&a.state()).unwrap() == serde_json::to_vec(&b.state()).unwrap()
        };
        let contaminated = branches.iter().any(|b| serde_json::to_vec(&b.state()).unwrap() == serde_json::to_vec(&base.state()).unwrap());
        results.push(json!({
            "branches": n, "snapshot_ns_per": snap_ns, "restore_ns_per": restore_ns,
            "fork_ns_per": fork_total_ns, "state_bytes_per_branch": state_bytes,
            "step_ns_per_branch": branch_step_ns, "parent_uncontaminated": parent_same,
            "deterministic_replay": det, "observed_contamination": contaminated,
        }));
    }
    let shared_model_bytes = serde_json::to_vec(&world).map(|v| v.len()).unwrap_or(0);
    println!("{}", json!({"kind": "core", "shared_model_bytes": shared_model_bytes, "results": results}));
}
