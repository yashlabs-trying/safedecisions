use serde_json::json;
use spatial_ir::*;
use std::fs;
use std::path::PathBuf;

fn main() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../benchmark/worlds");
    let world_path = dir.join("core_event_bounce.json");
    let text = fs::read_to_string(&world_path).expect("read");
    let world = World::from_json(&text).expect("world");
    let dt = world.backend.dt;
    let mut env = AgentEnv::from_world(world.clone(), &SimOptions::default()).expect("init");
    // Advance before event, snapshot, advance past event, snapshot after event.
    for _ in 0..450 { env.step(&[], dt).expect("step"); }
    let snap_before = env.snapshot();
    let state_before_bytes = serde_json::to_vec(env.state()).unwrap();
    let mut evs_after = Vec::new();
    for _ in 0..100 { let o = env.step(&[], dt).expect("step"); if !o.events.is_empty() { evs_after.push(o.events.clone()); } }
    let snap_after = env.snapshot();
    let after_bytes = serde_json::to_vec(env.state()).unwrap();
    // Deterministic branch replay from snapshot after event.
    let mut a = env.fork(); let mut b = env.fork();
    a.restore(&snap_after).expect("restore a"); b.restore(&snap_after).expect("restore b");
    for _ in 0..200 { a.step(&[], dt).expect("step a"); b.step(&[], dt).expect("step b"); }
    let deterministic = serde_json::to_vec(a.state()).unwrap() == serde_json::to_vec(b.state()).unwrap();
    // Parent contamination check: parent is unchanged by branch stepping.
    let parent_uncontaminated = serde_json::to_vec(env.state()).unwrap() == after_bytes;
    // Restore backwards to before event and step forward, compare with fresh branch from before-event snapshot.
    let mut c = env.fork(); c.restore(&snap_before).expect("restore c");
    let mut d = env.fork(); d.restore(&snap_before).expect("restore d");
    for _ in 0..550 { c.step(&[], dt).expect("step c"); d.step(&[], dt).expect("step d"); }
    let backward_restore_deterministic = serde_json::to_vec(c.state()).unwrap() == serde_json::to_vec(d.state()).unwrap()
        && serde_json::to_vec(env.state()).unwrap() == serde_json::to_vec(&env.snapshot().state).unwrap();
    // Mechanism revision check: rebuild world with changed mechanism version and attempt stale restore.
    let mut revised: World = World::from_json(&text).unwrap();
    revised.mechanisms[1].version = "1.0.1".into();
    let mut rev_env = AgentEnv::from_world(revised, &SimOptions::default()).expect("init revised");
    let stale_snapshot_rejected = rev_env.restore(&snap_after).is_err();
    let out = json!({"kind":"core_snapshot_qualification",
        "events_observed_between_snapshots": evs_after.len(),
        "snapshot_before_event_time": snap_before.time, "snapshot_after_event_time": snap_after.time,
        "deterministic_replay_after_event": deterministic,
        "parent_uncontaminated": parent_uncontaminated,
        "backward_restore_after_event_deterministic": backward_restore_deterministic,
        "stale_snapshot_after_mechanism_revision_rejected": stale_snapshot_rejected,
        "snapshot_bytes_estimate": serde_json::to_vec(&snap_after).unwrap().len(),
        "note": "core snapshot stores complete SimState (scalars, discrete, controls, entity pose/velocity, RNG) plus world revision fingerprint"});
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
}
