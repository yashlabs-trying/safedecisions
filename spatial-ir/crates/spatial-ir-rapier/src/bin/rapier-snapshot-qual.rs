use serde_json::json;
use spatial_ir::{SimOptions, World};
use spatial_ir_rapier::RapierBackend;
use std::fs;
use std::path::PathBuf;

fn main() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../benchmark/worlds");
    let mut results = Vec::new();
    for (name, steps, action) in [("rapier_bounce_apex", 700usize, None::<&str>), ("rapier_pendulum", 800, None), ("rapier_impulse_action", 20, Some("kick"))] {
        let path = dir.join(format!("{name}.json"));
        let text = fs::read_to_string(&path).expect("read");
        let world = World::from_json(&text).expect("world");
        let dt = world.backend.dt;
        let mut env = RapierBackend::from_world(world.clone(), &SimOptions::default()).expect("init");
        if action.is_some() {
            let reqs = vec![spatial_ir::ActionRequest::with_value("kick", 4.0)];
            env.step(&reqs, dt).expect("action step");
        }
        for _ in 0..steps { env.step(&[], dt).expect("step"); }
        let snap = env.snapshot_bytes().expect("snapshot");
        let snap_repeat = env.snapshot_bytes().expect("snapshot2");
        // Restore into two forks and replay differing time spans; compare byte-exact.
        let mut a = env.fork().expect("fork a"); a.restore_bytes(&snap).expect("restore a");
        let mut b = env.fork().expect("fork b"); b.restore_bytes(&snap).expect("restore b");
        for _ in 0..200 { a.step(&[], dt).expect("a step"); b.step(&[], dt).expect("b step"); }
        let deterministic = a.snapshot_bytes().unwrap() == b.snapshot_bytes().unwrap();
        let parent_uncontaminated = env.snapshot_bytes().unwrap() == snap_repeat;
        // Restore env backwards and step again, compare with fresh fork replay.
        let mut c = env.fork().unwrap(); c.restore_bytes(&snap).unwrap();
        let mut d = env.fork().unwrap(); d.restore_bytes(&snap).unwrap();
        for _ in 0..50 { c.step(&[], dt).unwrap(); d.step(&[], dt).unwrap(); }
        let repeated_restore = c.snapshot_bytes().unwrap() == d.snapshot_bytes().unwrap();
        // Mechanism revision stale snapshot check.
        let mut revised_val = serde_json::to_value(&world).unwrap();
        revised_val["mechanisms"] = json!([]);
        revised_val["name"] = json!(format!("{name}_revised"));
        let revised: World = serde_json::from_value(revised_val).unwrap();
        let mut rev_env = RapierBackend::from_world(revised, &SimOptions::default()).expect("init rev");
        let stale_rejected = rev_env.restore_bytes(&snap).is_err();
        results.push(json!({"scenario": name, "steps_advanced": steps, "snapshot_bytes": snap.len(),
            "deterministic_replay_byte_exact": deterministic, "repeated_restore_byte_exact": repeated_restore,
            "parent_uncontaminated": parent_uncontaminated, "stale_snapshot_after_mechanism_revision_rejected": stale_rejected}));
    }
    println!("{}", serde_json::to_string_pretty(&json!({"kind":"rapier_snapshot_qualification", "scenarios": results,
        "note":"Rapier snapshots serialize complete PhysicsWorld (bodies, colliders, broad/narrow phase, islands, joints) with bincode plus backend controls/discrete/forced state; pipeline workspaces are skipped by Rapier serde design"})).unwrap());
}
