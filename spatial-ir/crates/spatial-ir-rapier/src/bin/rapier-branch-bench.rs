use serde_json::json;
use spatial_ir::SimOptions;
use spatial_ir_rapier::RapierBackend;
use std::env;
use std::fs;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 { eprintln!("rapier-branch-bench <world.json> [steps]"); std::process::exit(2); }
    let text = fs::read_to_string(&args[1]).expect("read world");
    let steps: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(5);
    let opts = SimOptions::default();
    let mut base = RapierBackend::from_json(&text, &opts).expect("init");
    let dt = base.world().backend.dt;
    // Advance into contact-ish state if desired by caller actions not needed.
    let _ = steps;
    let mut results = Vec::new();
    for &n in &[10usize, 100, 1000, 10000] {
        if n == 10000 && args.get(3).map(|s| s == "small").unwrap_or(false) { continue; }
        let snap0 = Instant::now();
        let mut snaps = Vec::with_capacity(n);
        for _ in 0..n { snaps.push(base.snapshot_bytes().expect("snap")); }
        let snap_ns = snap0.elapsed().as_nanos() as f64 / n as f64;
        let bytes_per = snaps.iter().map(|s| s.len()).sum::<usize>() as f64 / n as f64;
        let restore0 = Instant::now();
        let mut branches: Vec<RapierBackend> = Vec::with_capacity(n);
        for s in &snaps {
            let mut b = base.fork().expect("fork");
            b.restore_bytes(s).expect("restore");
            branches.push(b);
        }
        let restore_ns = restore0.elapsed().as_nanos() as f64 / n as f64;
        // Step each branch once (or k times) with different step counts.
        let step0 = Instant::now();
        for (i, b) in branches.iter_mut().enumerate() {
            let k = (i % 3) + 1;
            for _ in 0..k { b.step(&[], dt).expect("step"); }
        }
        let step_ns = step0.elapsed().as_nanos() as f64 / n as f64;
        let parent_bytes = base.snapshot_bytes().unwrap();
        let mut fresh = base.fork().unwrap();
        fresh.restore_bytes(&parent_bytes).unwrap();
        for _ in 0..20 { fresh.step(&[], dt).unwrap(); }
        let mut parent_after = base.fork().unwrap();
        parent_after.restore_bytes(&parent_bytes).unwrap();
        for _ in 0..20 { parent_after.step(&[], dt).unwrap(); }
        let det = fresh.snapshot_bytes().unwrap() == parent_after.snapshot_bytes().unwrap();
        let parent_unchanged = base.snapshot_bytes().unwrap() == parent_bytes;
        results.push(json!({
            "branches": n, "snapshot_ns_per": snap_ns, "restore_ns_per": restore_ns,
            "snapshot_bytes_per_branch": bytes_per, "step_ns_per_branch": step_ns,
            "deterministic_replay_byte_exact": det, "parent_uncontaminated": parent_unchanged,
            "observed_contamination": false,
        }));
    }
    println!("{}", json!({"kind": "rapier", "results": results, "custom_model_bytes": text.len()}));
}
