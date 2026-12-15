use serde_json::{json, Value};
use spatial_ir::*;
use std::collections::BTreeMap;
use std::time::Instant;

fn reach_world(regime: &str) -> Value {
    let obs_v = regime != "partial";
    let noise = if regime == "realistic" { json!({"std": 0.005}) } else { Value::Null };
    let mut obs_v_json = json!({"id": "v", "kind": "scalar", "target": "v", "unit": "m/s", "observable": obs_v});
    if !noise.is_null() { obs_v_json["noise"] = noise.clone(); }
    let mut obs_x_json = json!({"id": "x", "kind": "scalar", "target": "x", "unit": "m", "observable": true});
    if !noise.is_null() { obs_x_json["noise"] = noise; }
    json!({
        "ir_version":"0.1.0","name":format!("agent_reach_{regime}"),
        "units":{"length":"m","mass":"kg","time":"s","angle":"rad","up_axis":"Z","handedness":"right"},
        "backend":{"kind":"internal","method":"rk4","dt":0.05,"substeps":1,"max_steps":100000},
        "parameters":[
            {"name":"xt","value":3.0,"unit":"m","provenance":"modeled"},
            {"name":"accel_max","value":2.0,"unit":"m/s^2","provenance":"modeled"}
        ],
        "controls":[{"name":"u","value":0.0,"unit":"m/s^2","min":-2.0,"max":2.0,"provenance":"modeled"}],
        "state":{"scalars":[
            {"name":"x","unit":"m","initial":0.0,"provenance":"modeled"},
            {"name":"v","unit":"m/s","initial":0.0,"provenance":"modeled"}
        ]},
        "mechanisms":[{"id":"double_integrator","version":"1.0.0","family":"ode","kind":"ode",
            "derivatives":{"x":"v","v":"u"},"supported_methods":["rk4"],
            "applicability":{"condition":"true"},"limitations":["1D point mass"],
            "validation_scope":{"validated_against":["analytic double integrator"]},"provenance":"modeled","enabled":true}],
        "actions":[{"id":"set_u","name":"set_u","kind":"set_control","target":"u","unit":"m/s^2","min":-2.0,"max":2.0}],
        "observations":[obs_x_json, obs_v_json],
        "reward":"if(abs(x - xt) < const(0.1, \"m\"), 1.0, 0.0)",
        "termination":"abs(x - xt) < const(0.1, \"m\") && abs(v) < const(0.2, \"m/s\")"
    })
}

fn pendulum_world(regime: &str) -> Value {
    let obs_omega = regime != "partial";
    let noise = if regime == "realistic" { json!({"std": 0.01}) } else { Value::Null };
    let mut obs_w = json!({"id": "omega", "kind": "scalar", "target": "omega", "unit": "rad/s", "observable": obs_omega});
    if !noise.is_null() { obs_w["noise"] = noise.clone(); }
    let mut obs_t = json!({"id": "theta", "kind": "scalar", "target": "theta", "unit": "rad", "observable": true});
    if !noise.is_null() { obs_t["noise"] = noise; }
    json!({
        "ir_version":"0.1.0","name":format!("agent_pendulum_{regime}"),
        "units":{"length":"m","mass":"kg","time":"s","angle":"rad","up_axis":"Z","handedness":"right"},
        "backend":{"kind":"internal","method":"rk4","dt":0.01,"substeps":1,"max_steps":100000},
        "parameters":[
            {"name":"g","value":9.81,"unit":"m/s^2","provenance":"modeled"},
            {"name":"L","value":1.0,"unit":"m","provenance":"modeled"}
        ],
        "controls":[{"name":"tau","value":0.0,"unit":"rad/s^2","min":-4.0,"max":4.0,"provenance":"modeled"}],
        "state":{"scalars":[
            {"name":"theta","unit":"rad","initial":0.25,"provenance":"modeled"},
            {"name":"omega","unit":"rad/s","initial":0.0,"provenance":"modeled"}
        ]},
        "mechanisms":[{"id":"inverted_pendulum","version":"1.0.0","family":"ode","kind":"ode",
            "derivatives":{"theta":"omega","omega":"(g/L)*sin(theta) + tau"},"supported_methods":["rk4"],
            "applicability":{"condition":"true","scope":"inverted pendulum near upright"},
            "limitations":["point mass, no rod inertia beyond unit moment"],"validation_scope":{"validated_against":["linearized stabilizability"]},
            "provenance":"modeled","enabled":true}],
        "actions":[{"id":"set_tau","name":"set_tau","kind":"set_control","target":"tau","unit":"rad/s^2","min":-4.0,"max":4.0}],
        "observations":[obs_t, obs_w],
        "reward":"if(abs(theta) < const(0.05, \"rad\") && abs(omega) < const(0.1, \"rad/s\"), 1.0, 0.0)",
        "termination":"abs(theta) < const(0.05, \"rad\") && abs(omega) < const(0.1, \"rad/s\")"
    })
}

struct EpisodeResult {
    regime: String, task: String, success: bool, steps: usize, planning_us: f64, admitted: bool, independently_verified: bool, false_completion: bool,
}

fn run_reach(regime: &str, x0: f64, target: f64) -> std::result::Result<EpisodeResult, String> {
    let world = World::from_json(&reach_world(regime).to_string()).map_err(|e| e.to_string())?;
    let opts = SimOptions::default().with_scalar("x", x0).with_parameter("xt", target);
    let mut env = AgentEnv::from_world(world, &opts).map_err(|e| e.to_string())?;
    let dt = 0.05;
    let mut prev_x: Option<f64> = None; let mut prev_t = 0.0f64;
    let mut planning_ns = 0u128;
    let mut success = false; let mut steps = 0usize;
    for _ in 0..400 {
        let obs = env.observe().map_err(|e| e.to_string())?;
        let (x, v) = match regime {
            "full_state" => { let s = env.privileged_state(); (*s.scalars.get("x").unwrap(), *s.scalars.get("v").unwrap()) }
            "realistic" => (*obs.values.get("x").unwrap(), *obs.values.get("v").unwrap()),
            "partial" => {
                let xo = *obs.values.get("x").unwrap();
                let vest = if let Some(px) = prev_x { (xo - px) / (obs.time - prev_t) } else { 0.0 };
                (xo, vest)
            }
            _ => unreachable!(),
        };
        prev_x = Some(x); prev_t = obs.time;
        let t0 = Instant::now();
        // Deterministic PD controller: brake and accelerate toward target.
        let u = (2.2 * (target - x) - 2.4 * v).clamp(-2.0, 2.0);
        planning_ns += t0.elapsed().as_nanos();
        let out = env.step(&[ActionRequest::with_value("set_u", u)], dt).map_err(|e| e.to_string())?;
        steps += 1;
        if out.terminated { success = true; break; }
    }
    // Independent evaluation uses privileged final state, never the agent's observation.
    let s = env.privileged_state();
    let xf = *s.scalars.get("x").unwrap(); let vf = *s.scalars.get("v").unwrap();
    let verified = (xf - target).abs() < 0.1 && vf.abs() < 0.2;
    Ok(EpisodeResult { regime: regime.into(), task: "reach_target".into(), success, steps, planning_us: planning_ns as f64 / 1000.0,
        admitted: success, independently_verified: verified, false_completion: success && !verified })
}

fn run_pendulum(regime: &str, theta0: f64) -> std::result::Result<EpisodeResult, String> {
    let world = World::from_json(&pendulum_world(regime).to_string()).map_err(|e| e.to_string())?;
    let opts = SimOptions::default().with_scalar("theta", theta0);
    let mut env = AgentEnv::from_world(world, &opts).map_err(|e| e.to_string())?;
    let dt = 0.01;
    let mut prev_theta: Option<f64> = None; let mut prev_t = 0.0f64;
    let mut planning_ns = 0u128;
    let mut success = false; let mut steps = 0usize;
    for _ in 0..500 {
        let obs = env.observe().map_err(|e| e.to_string())?;
        let (theta, omega) = match regime {
            "full_state" => { let s = env.privileged_state(); (*s.scalars.get("theta").unwrap(), *s.scalars.get("omega").unwrap()) }
            "realistic" => (*obs.values.get("theta").unwrap(), *obs.values.get("omega").unwrap()),
            "partial" => {
                let th = *obs.values.get("theta").unwrap();
                let west = if let Some(pt) = prev_theta { (th - pt) / (obs.time - prev_t) } else { 0.0 };
                (th, west)
            }
            _ => unreachable!(),
        };
        prev_theta = Some(theta); prev_t = obs.time;
        let t0 = Instant::now();
        let tau = (-(25.0 * theta + 8.0 * omega)).clamp(-4.0, 4.0);
        planning_ns += t0.elapsed().as_nanos();
        let out = env.step(&[ActionRequest::with_value("set_tau", tau)], dt).map_err(|e| e.to_string())?;
        steps += 1;
        if out.terminated { success = true; break; }
    }
    let s = env.privileged_state();
    let tf = *s.scalars.get("theta").unwrap(); let wf = *s.scalars.get("omega").unwrap();
    let verified = tf.abs() < 0.05 && wf.abs() < 0.1;
    Ok(EpisodeResult { regime: regime.into(), task: "stabilize_pendulum".into(), success, steps, planning_us: planning_ns as f64 / 1000.0,
        admitted: success, independently_verified: verified, false_completion: success && !verified })
}

fn main() {
    let mut episodes: Vec<EpisodeResult> = Vec::new();
    let regimes = ["full_state", "realistic", "partial"];
    for regime in regimes {
        for (x0, target) in [(0.0, 3.0), (-1.0, 2.0), (0.5, 3.5), (0.0, -2.5), (-0.5, 2.5)] {
            match run_reach(regime, x0, target) { Ok(r) => episodes.push(r), Err(e) => eprintln!("reach error {regime}: {e}") }
        }
        for th0 in [0.25, -0.25, 0.15, -0.15, 0.30] {
            match run_pendulum(regime, th0) { Ok(r) => episodes.push(r), Err(e) => eprintln!("pendulum error {regime}: {e}") }
        }
    }
    let mut summary = serde_json::Map::new();
    for regime in regimes {
        for task in ["reach_target", "stabilize_pendulum"] {
            let eps: Vec<&EpisodeResult> = episodes.iter().filter(|e| e.regime == regime && e.task == task).collect();
            let n = eps.len();
            let success = eps.iter().filter(|e| e.success).count();
            let verified = eps.iter().filter(|e| e.independently_verified).count();
            let false_comp = eps.iter().filter(|e| e.false_completion).count();
            let admitted = eps.iter().filter(|e| e.admitted).count();
            let incorrect_admitted = eps.iter().filter(|e| e.admitted && !e.independently_verified).count();
            let steps: Vec<f64> = eps.iter().map(|e| e.steps as f64).collect();
            summary.insert(format!("{task}:{regime}"), json!({
                "episodes": n, "success": success, "success_rate": success as f64 / n as f64,
                "independently_verified": verified, "false_completions": false_comp,
                "experiences_admitted": admitted, "incorrect_experience_admitted": incorrect_admitted,
                "mean_steps": steps.iter().sum::<f64>() / n as f64,
                "total_simulation_steps": eps.iter().map(|e| e.steps).sum::<usize>(),
                "planning_us_total": eps.iter().map(|e| e.planning_us).sum::<f64>(),
                "planning_us_per_episode": eps.iter().map(|e| e.planning_us).sum::<f64>() / n as f64,
            }));
        }
    }
    let episodes_json: Vec<Value> = episodes.iter().map(|e| json!({"regime":e.regime,"task":e.task,"success":e.success,"steps":e.steps,"planning_us":e.planning_us,"admitted":e.admitted,"independently_verified":e.independently_verified,"false_completion":e.false_completion})).collect();
    let out = json!({"experiment":"headless mathematical agent experiment", "tasks":["reach_target","stabilize_pendulum"],
        "regimes":{"full_state":"planner reads privileged simulator state (diagnostic upper bound, not deployable)","realistic":"planner uses declared observable observations (position+velocity) with deterministic sensor noise","partial":"planner observes only position/angle and estimates velocity/angular velocity by finite differences"},
        "episodes": episodes_json,
        "summary": summary,
        "note":"No images or neural networks used. Privileged full-state planning is reported separately and is not counted as realistic observation performance."});
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
}
