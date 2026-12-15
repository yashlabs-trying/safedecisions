use std::path::PathBuf;
fn main() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let world = dir.join("../../examples/worlds/bridge_robot.json");
    match spatial_ir_bridge::run_bridge_demo(world.to_str().unwrap()) {
        Ok(v) => { println!("{}", serde_json::to_string_pretty(&v).unwrap()); }
        Err(e) => { eprintln!("bridge demo failed: {e}"); std::process::exit(1); }
    }
}
