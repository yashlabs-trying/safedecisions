use rapier3d::prelude::*;
use serde_json::json;
use spatial_ir::SimOptions;
use spatial_ir_rapier::RapierBackend;
use std::env;
use std::fs;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 { eprintln!("rapier-bench <spatial-world.json|native> <steps> [dt]"); std::process::exit(2); }
    let steps: usize = args[2].parse().expect("steps");
    let dt_arg: Option<f64> = args.get(3).and_then(|s| s.parse().ok());
    if args[1] == "native" {
        // Native headless Rapier baseline: ground + falling sphere with same-ish body count.
        let dt = dt_arg.unwrap_or(1.0 / 240.0);
        let t0 = Instant::now();
        let mut pw = PhysicsWorld::new();
        pw.gravity = Vector::new(0.0, 0.0, -9.81);
        pw.integration_parameters.dt = dt as f32;
        let (_ground, _) = pw.insert(RigidBodyBuilder::fixed().translation(Vector::new(0.0,0.0,-0.5)), ColliderBuilder::cuboid(10.0,10.0,0.5).friction(0.5).restitution(0.5));
        let (ball, _) = pw.insert(RigidBodyBuilder::dynamic().translation(Vector::new(0.0,0.0,2.0)), ColliderBuilder::ball(0.5).friction(0.5).restitution(0.5).density(1.0));
        let build_s = t0.elapsed().as_secs_f64();
        let t1 = Instant::now();
        for _ in 0..steps { pw.step(); }
        let sim_s = t1.elapsed().as_secs_f64();
        let b = &pw.bodies[ball];
        println!("{}", json!({"kind":"native_rapier","steps":steps,"dt":dt,"build_s":build_s,"sim_s":sim_s,"steps_per_sec": steps as f64 / sim_s, "final_pos": [b.translation().x, b.translation().y, b.translation().z]}));
        return;
    }
    let text = fs::read_to_string(&args[1]).expect("read");
    let opts = SimOptions::default();
    let t0 = Instant::now();
    let mut b = RapierBackend::from_json(&text, &opts).expect("compile world");
    let compile_s = t0.elapsed().as_secs_f64();
    let dt = dt_arg.unwrap_or(b.world().backend.dt);
    let t1 = Instant::now();
    let mut ok = true;
    for _ in 0..steps {
        if b.step(&[], dt).is_err() { ok = false; break; }
    }
    let sim_s = t1.elapsed().as_secs_f64();
    println!("{}", json!({"kind":"spatial_ir_rapier","world":b.world().name,"steps":steps,"dt":dt,"compile_s":compile_s,"sim_s":sim_s,"steps_per_sec": steps as f64 / sim_s, "ok": ok, "bodies": b.body_count()}));
}
