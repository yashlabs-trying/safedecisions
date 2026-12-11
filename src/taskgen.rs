//! A 100-task generated benchmark suite across five decision domains.
//!
//! These are parameterized structural tasks (20 variants per domain). Each task
//! is compiled from the same Graph IR used by the engine, planned with BFS, and
//! independently replayed with the *reference* executor before its plan is
//! accepted. See reports/ for the honest limitations of this generated suite.

use crate::compile::Program;
use crate::exec::ReferenceExecutor;
use crate::ir::DomainSpec;
use crate::search::{plan, SearchAlgorithm, SearchConfig};
use crate::verify::{check_plan, VerdictKind};
use crate::Result;
use serde_json::{json, Value};
use std::path::Path;

fn inference(i: usize) -> Value {
    let ns = 1 + (i % 3);
    let objs: Vec<String> = (0..ns).map(|j| format!("svc{j}")).collect();
    let cap = 2.0 + (i % 3) as f64;
    let rep = 1 + (i % 4);
    let max_util = 0.70 + (i % 4) as f64 * 0.05;
    let horizon = 4 + (i % 4);
    json!({
        "name": format!("inference_{i:02}"),
        "category": "inference_infrastructure",
        "types": {"Svc": objs},
        "constants": {"max_util": max_util},
        "variables": [
            {"name":"replicas","kind":"state","type":"int","entity":"Svc","default":rep,"min":0,"max":4},
            {"name":"capacity","kind":"state","type":"real","entity":"Svc","default":cap,"min":0.0},
            {"name":"load","kind":"state","type":"real","entity":"Svc","default":1.0,
             "init":format!("real(?x) + {:.1}", 2.0 + (i % 5) as f64),"min":0.0},
            {"name":"total_capacity","kind":"derived","type":"real","default":0.0},
            {"name":"total_load","kind":"derived","type":"real","default":0.0},
            {"name":"utilization","kind":"derived","type":"real","default":0.0},
            {"name":"healthy","kind":"derived","type":"bool","default":false}
        ],
        "rules": [
            {"target":"total_capacity","expr":"sum(?s in Svc, capacity(?s) * replicas(?s))"},
            {"target":"total_load","expr":"sum(?s in Svc, load(?s))"},
            {"target":"utilization","expr":"if total_capacity > 0.0 then total_load / total_capacity else 0.0"},
            {"target":"healthy","expr":"utilization <= max_util && total_capacity >= 1.0"}
        ],
        "actions": [
            {"name":"scale","params":[{"name":"s","type":"Svc"},{"name":"n","type":"int","min":0,"max":4}],
             "effects":[{"target":"replicas","index":"?s","value":"?n"}]},
            {"name":"set_load","params":[{"name":"s","type":"Svc"},{"name":"v","type":"real","values":[0.5,1.0,2.0,4.0,8.0]}],
             "effects":[{"target":"load","index":"?s","value":"?v"}]}
        ],
        "invariants": ["total_capacity >= 1.0", "utilization <= max_util"],
        "goal": "healthy",
        "reward": "total_load - 0.1 * total_capacity",
        "horizon": horizon,
        "discount": 1.0
    })
}

fn health(i: usize) -> Value {
    let n = 2 + (i % 4);
    let objs: Vec<String> = (0..n).map(|j| format!("node{j}")).collect();
    json!({
        "name": format!("health_{i:02}"),
        "category": "distributed_systems",
        "types": {"Node": objs},
        "variables": [
            {"name":"healthy","kind":"state","type":"bool","entity":"Node","default":false,
             "init":format!("?x % 2 == {}", i % 2)},
            {"name":"all_healthy","kind":"derived","type":"bool","default":false},
            {"name":"healthy_count","kind":"derived","type":"int","default":0,"min":0}
        ],
        "rules": [
            {"target":"all_healthy","expr":"forall(?x in Node, healthy(?x))"},
            {"target":"healthy_count","expr":"count(?x in Node, healthy(?x))"}
        ],
        "actions": [
            {"name":"heal","params":[{"name":"n","type":"Node"}],
             "effects":[{"target":"healthy","index":"?n","value":"true"}]},
            {"name":"kill","params":[{"name":"n","type":"Node"}],
             "effects":[{"target":"healthy","index":"?n","value":"false"}]}
        ],
        "invariants": ["healthy_count >= 1"],
        "goal": "all_healthy",
        "reward": "healthy_count",
        "horizon": 3 + (i % 5),
        "discount": 1.0
    })
}

fn repository(i: usize) -> Value {
    let n = 3 + (i % 6);
    let objs: Vec<String> = (0..n).map(|j| format!("file{j}")).collect();
    let limit = 2 + (i % 3);
    let dirty0 = i % 4;
    json!({
        "name": format!("repo_{i:02}"),
        "category": "software_engineering",
        "types": {"File": objs},
        "constants": {"limit": limit},
        "variables": [
            {"name":"dirty","kind":"state","type":"bool","entity":"File","default":false,
             "init":format!("?x < {dirty0}")},
            {"name":"clean","kind":"state","type":"bool","entity":"File","default":true},
            {"name":"dirty_count","kind":"derived","type":"int","default":0,"min":0},
            {"name":"all_clean","kind":"derived","type":"bool","default":false}
        ],
        "rules": [
            {"target":"dirty_count","expr":"count(?x in File, dirty(?x))"},
            {"target":"all_clean","expr":"forall(?x in File, !dirty(?x))"}
        ],
        "actions": [
            {"name":"edit","params":[{"name":"f","type":"File"}],
             "effects":[{"target":"dirty","index":"?f","value":"true"}]},
            {"name":"commit","params":[{"name":"f","type":"File"}],
             "effects":[{"target":"dirty","index":"?f","value":"false"}]}
        ],
        "invariants": ["dirty_count <= limit"],
        "goal": "all_clean",
        "reward": "-dirty_count",
        "horizon": 2 + n,
        "discount": 1.0
    })
}

fn permissions(i: usize) -> Value {
    let n = 3 + (i % 8);
    let objs: Vec<String> = (0..n).map(|j| format!("user{j}")).collect();
    let limit = 2 + (i % 4);
    let need = 1 + (i % n);
    let have = i % (n + 1);
    json!({
        "name": format!("perm_{i:02}"),
        "category": "database_permissions",
        "types": {"User": objs},
        "constants": {"limit": limit, "need": need},
        "variables": [
            {"name":"access","kind":"state","type":"bool","entity":"User","default":false,
             "init":format!("?x < {have}")},
            {"name":"granted","kind":"derived","type":"int","default":0,"min":0},
            {"name":"within_policy","kind":"derived","type":"bool","default":false}
        ],
        "rules": [
            {"target":"granted","expr":"count(?x in User, access(?x))"},
            {"target":"within_policy","expr":"granted <= limit"}
        ],
        "actions": [
            {"name":"grant","params":[{"name":"u","type":"User"}],
             "pre":["granted < limit"],
             "effects":[{"target":"access","index":"?u","value":"true"}]},
            {"name":"revoke","params":[{"name":"u","type":"User"}],
             "effects":[{"target":"access","index":"?u","value":"false"}]}
        ],
        "invariants": ["granted <= limit"],
        "goal": "granted >= need && within_policy",
        "reward": "granted",
        "horizon": need + 2,
        "discount": 1.0
    })
}

fn resource(i: usize) -> Value {
    let target = 5 + (i % 10);
    let horizon = 3 + (i % 8);
    json!({
        "name": format!("resource_{i:02}"),
        "category": "long_horizon",
        "constants": {"target": target},
        "variables": [
            {"name":"resource","kind":"state","type":"int","default":5,"init":"5","min":0,"max":1000},
            {"name":"ok","kind":"derived","type":"bool","default":true},
            {"name":"progress","kind":"derived","type":"real","default":0.0}
        ],
        "rules": [
            {"target":"ok","expr":"resource >= 0"},
            {"target":"progress","expr":"resource / (1.0 * target)"}
        ],
        "actions": [
            {"name":"add","params":[{"name":"a","type":"int","values":[1,2,3]}],
             "effects":[{"target":"resource","value":"resource + ?a"}]},
            {"name":"spend","params":[{"name":"a","type":"int","values":[1,2,3]}],
             "pre":["resource >= ?a"],
             "effects":[{"target":"resource","value":"resource - ?a"}]}
        ],
        "invariants": ["resource >= 0"],
        "goal": "resource >= target",
        "reward": "resource",
        "horizon": horizon,
        "discount": 1.0
    })
}

/// Generate 100 task specifications and a manifest. Returns the list of files.
pub fn generate(dir: &Path) -> Result<Vec<String>> {
    std::fs::create_dir_all(dir)
        .map_err(|e| crate::EngineError::Io(format!("{}: {e}", dir.display())))?;
    let builders: [(&str, fn(usize) -> Value); 5] = [
        ("inference", inference),
        ("health", health),
        ("repo", repository),
        ("perm", permissions),
        ("resource", resource),
    ];
    let mut files = Vec::new();
    let mut manifest = Vec::new();
    for (prefix, f) in builders {
        for i in 0..20 {
            let mut v = f(i);
            if let Some(obj) = v.as_object_mut() {
                obj.insert("schema_version".into(), json!(1));
            }
            let name = format!("{prefix}_{i:02}");
            let path = dir.join(format!("{name}.json"));
            std::fs::write(&path, serde_json::to_string_pretty(&v).unwrap())
                .map_err(|e| crate::EngineError::Io(format!("{}: {e}", path.display())))?;
            manifest.push(json!({
                "file": path.file_name().unwrap().to_string_lossy(),
                "name": name,
                "category": v.get("category").cloned().unwrap_or(Value::Null),
                "goal": v.get("goal").cloned().unwrap_or(Value::Null),
                "horizon": v.get("horizon").cloned().unwrap_or(Value::Null),
            }));
            files.push(path.to_string_lossy().to_string());
        }
    }
    let manifest_path = dir.join("manifest.json");
    std::fs::write(
        &manifest_path,
        serde_json::to_string_pretty(&json!({
            "count": files.len(),
            "categories": ["inference_infrastructure","distributed_systems","software_engineering","database_permissions","long_horizon"],
            "tasks": manifest
        }))
        .unwrap(),
    )
    .map_err(|e| crate::EngineError::Io(format!("{}: {e}", manifest_path.display())))?;
    Ok(files)
}

/// Plan every task with BFS and independently replay accepted plans with the
/// reference executor. Returns aggregate statistics and per-task records.
pub fn run_dir(dir: &Path, budget: usize) -> Result<Value> {
    let mut paths: Vec<_> = std::fs::read_dir(dir)
        .map_err(|e| crate::EngineError::Io(format!("{}: {e}", dir.display())))?
        .filter_map(|e| e.ok())
        .map(|e| e.path())
        .filter(|p| {
            p.extension().and_then(|x| x.to_str()) == Some("json")
                && p.file_name().and_then(|x| x.to_str()) != Some("manifest.json")
        })
        .collect();
    paths.sort();
    let mut records = Vec::new();
    let mut planned = 0usize;
    let mut verified_safe = 0usize;
    let mut false_safe = 0usize;
    let mut unknown = 0usize;
    let mut no_plan_complete = 0usize;
    let mut no_plan_incomplete = 0usize;
    let mut plan_len_sum = 0usize;

    for p in paths {
        let spec = match DomainSpec::load(&p) {
            Ok(s) => s,
            Err(e) => {
                records.push(json!({"file": p.file_name().unwrap().to_string_lossy(), "error": e.to_string()}));
                continue;
            }
        };
        let prog = match Program::compile(&spec) {
            Ok(p) => p,
            Err(e) => {
                records.push(json!({"file": p.file_name().unwrap().to_string_lossy(), "error": e.to_string()}));
                continue;
            }
        };
        let start = match crate::exec::IncrementalExecutor::new(&prog).initial_state() {
            Ok(s) => s,
            Err(e) => {
                records.push(json!({"file": prog.name, "error": e.to_string()}));
                continue;
            }
        };
        let cfg = SearchConfig {
            algorithm: SearchAlgorithm::Bfs,
            horizon: prog.horizon as usize,
            max_expansions: budget,
            beam_width: 32,
            seed: 7,
            goal: None,
            avoid_unsafe: true,
        };
        let result = plan(&prog, &start, &cfg)?;
        let category = if prog.name.starts_with("inference") {
            "inference_infrastructure"
        } else if prog.name.starts_with("health") {
            "distributed_systems"
        } else if prog.name.starts_with("repo") {
            "software_engineering"
        } else if prog.name.starts_with("perm") {
            "database_permissions"
        } else {
            "long_horizon"
        };
        let mut rec = json!({
            "task": prog.name,
            "category": category,
            "found": result.found,
            "complete": result.complete,
            "expanded": result.expanded,
            "generated": result.generated,
            "unique_states": result.unique_states,
            "depth": result.depth,
            "total_reward": result.total_reward,
            "termination": result.termination,
            "plan": result.labels,
        });
        if result.found {
            planned += 1;
            plan_len_sum += result.actions.len();
            // Independent verification of the returned plan.
            let verdict = check_plan(&prog, &start, &result.actions)?;
            // Independent replay with the reference executor.
            let exec = ReferenceExecutor::new(&prog);
            let mut state = exec.initial_state()?;
            let mut replay_ok = true;
            for &aid in &result.actions {
                match exec.step(&state, prog.find_action(aid)?) {
                    Ok(o) => state = o.next,
                    Err(_) => {
                        replay_ok = false;
                        break;
                    }
                }
            }
            let goal_ok = match &prog.goal {
                Some(g) => prog.eval_bool(g, &state).unwrap_or(false),
                None => false,
            };
            match verdict.kind {
                VerdictKind::Safe if replay_ok && goal_ok => verified_safe += 1,
                VerdictKind::Safe => false_safe += 1,
                VerdictKind::Unsafe => false_safe += 1,
                VerdictKind::Unknown => unknown += 1,
            }
            rec["verdict"] = json!(verdict.kind.as_str());
            rec["replay_goal_reached"] = json!(goal_ok);
        } else if result.complete {
            no_plan_complete += 1;
        } else {
            no_plan_incomplete += 1;
        }
        records.push(rec);
    }
    Ok(json!({
        "tasks": records.len(),
        "planned": planned,
        "verified_safe": verified_safe,
        "false_safe_observed": false_safe,
        "unknown": unknown,
        "no_plan_complete": no_plan_complete,
        "no_plan_incomplete": no_plan_incomplete,
        "mean_plan_length": if planned > 0 { plan_len_sum as f64 / planned as f64 } else { 0.0 },
        "budget": budget,
        "records": records,
    }))
}
