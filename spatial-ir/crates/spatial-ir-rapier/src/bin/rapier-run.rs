use spatial_ir::{SimOptions};
use spatial_ir_rapier::RapierBackend;
use std::env;
use std::fs;
fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 { eprintln!("rapier-run <world.json> <steps> [dt]"); std::process::exit(2); }
    let text = fs::read_to_string(&args[1]).expect("read");
    let steps: usize = args[2].parse().expect("steps");
    let mut opts = SimOptions::default();
    let mut b = RapierBackend::from_json(&text, &opts).expect("init");
    let dt = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(b.world().backend.dt);
    opts.seed = 0; let _ = opts;
    for i in 0..steps {
        let out = b.step(&[], dt).expect("step");
        if i < 3 || i + 1 == steps || !out.events.is_empty() {
            println!("step {} t={:.4} z={:.6} vz={:.6} contacts={:?} pen={:.3e} events={:?}", i+1, out.time, b.entity_position("ball").unwrap().z, b.entity_linear_velocity("ball").unwrap().z, b.contact_count(), b.max_penetration(), out.events);
        }
    }
    let snap = b.snapshot_bytes().expect("snap");
    println!("snapshot bytes {}", snap.len());
    let mut c = b.fork().expect("fork");
    for _ in 0..10 { c.step(&[], dt).expect("cstep"); }
    let forked_z = c.entity_position("ball").unwrap().z;
    // Ensure parent not contaminated.
    let parent_z = b.entity_position("ball").unwrap().z;
    println!("parent_z {:.6} fork_after_10_z {:.6} parent_still {:.6} contamin={}", parent_z, forked_z, b.entity_position("ball").unwrap().z, (parent_z - b.entity_position("ball").unwrap().z).abs() > 1e-12);
}
