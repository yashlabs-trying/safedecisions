//! Scaling benchmarks for the reference and incremental executors.

use crate::compile::Program;
use crate::exec::{IncrementalExecutor, ReferenceExecutor};
use crate::ir::DomainSpec;
use crate::state::State;
use crate::{Result, Value};
use serde_json::json;
use std::hint::black_box;
use std::time::Instant;

/// Build a synthetic per-entity workload. `batch` entities are mutated by a
/// single grounded action; everything else is independent per-entity derived
/// state. With `global=true`, a global aggregate rule and a global reward force
/// a full O(n) recomputation/aggregation every step.
pub fn spec_json(n: usize, batch: usize, global: bool) -> Result<String> {
    let objs: Vec<String> = (0..n).map(|i| format!("s{i}")).collect();
    let mut variables = vec![
        json!({"name":"load","kind":"state","type":"real","entity":"Svc","default":1.0,"min":0.0}),
        json!({"name":"slots","kind":"state","type":"int","entity":"Svc","default":8,"min":1,"max":1000000}),
        json!({"name":"headroom","kind":"derived","type":"real","entity":"Svc","default":0.0}),
    ];
    let mut rules = vec![json!({"target":"headroom","foreach":"Svc","expr":"slots(?x) - load(?x)"})];
    let mut reward = "headroom(s0)".to_string();
    if global {
        variables.push(json!({"name":"total_headroom","kind":"derived","type":"real","default":0.0}));
        rules.push(json!({"target":"total_headroom","expr":"sum(?x in Svc, headroom(?x))"}));
        reward = "total_headroom".to_string();
    }
    let mut effects = Vec::with_capacity(batch);
    for i in 0..batch.min(n) {
        effects.push(json!({
            "target":"load","index":format!("s{i}"),
            "value":format!("load(s{i}) + 1.0")
        }));
    }
    let spec = json!({
        "name": format!("bench_n{n}_b{batch}_{}", if global {"global"} else {"local"}),
        "types": {"Svc": objs},
        "variables": variables,
        "rules": rules,
        "actions": [
            {"name":"batch","params":[],"effects":effects,"cost":1.0}
        ],
        "invariants": ["slots(s0) >= 1"],
        "reward": reward,
        "horizon": 10000,
        "discount": 1.0
    });
    Ok(spec.to_string())
}

fn compile(n: usize, batch: usize, global: bool) -> Result<(Program, f64)> {
    let text = spec_json(n, batch, global)?;
    let spec = DomainSpec::from_json_str(&text)?;
    let t0 = Instant::now();
    let prog = Program::compile(&spec)?;
    Ok((prog, t0.elapsed().as_secs_f64() * 1000.0))
}

fn time_ref(prog: &Program, steps: usize, reps: usize) -> Result<(f64, usize, Vec<f64>)> {
    let exec = ReferenceExecutor::new(prog);
    let init = exec.initial_state()?;
    let action = &prog.actions[0];
    // warmup
    {
        let mut s = init.clone();
        for _ in 0..steps.min(50) {
            s = exec.step(&s, action)?.next;
        }
        black_box(s);
    }
    let mut samples = Vec::new();
    let mut transitions = 0usize;
    let mut slots_changed = 0usize;
    for _ in 0..reps {
        let mut s = init.clone();
        let t0 = Instant::now();
        for _ in 0..steps {
            let o = exec.step(&s, action)?;
            slots_changed += o.changed_slots.len();
            s = o.next;
            transitions += 1;
            black_box(&s);
        }
        samples.push(t0.elapsed().as_secs_f64() * 1000.0 / steps as f64);
    }
    Ok((
        median(&mut samples),
        slots_changed / transitions.max(1),
        samples,
    ))
}

fn time_inc(prog: &Program, steps: usize, reps: usize) -> Result<(f64, usize, usize, Vec<f64>)> {
    time_inc_features(prog, steps, reps, true, true)
}

fn time_inc_features(
    prog: &Program,
    steps: usize,
    reps: usize,
    adaptive: bool,
    direct: bool,
) -> Result<(f64, usize, usize, Vec<f64>)> {
    let exec = IncrementalExecutor::with_features(prog, adaptive, direct);
    let init = exec.initial_state()?;
    let action = &prog.actions[0];
    {
        let mut s = init.fork();
        for _ in 0..steps.min(50) {
            s = exec.step(&s, action)?.next;
        }
        black_box(s);
    }
    let mut samples = Vec::new();
    let mut transitions = 0usize;
    let mut rule_slots = 0usize;
    let mut changed = 0usize;
    for _ in 0..reps {
        let mut s = init.fork();
        let t0 = Instant::now();
        for _ in 0..steps {
            let o = exec.step(&s, action)?;
            rule_slots += o.rule_slots_evaluated;
            changed += o.changed_slots;
            s = o.next;
            transitions += 1;
            black_box(&s);
        }
        samples.push(t0.elapsed().as_secs_f64() * 1000.0 / steps as f64);
    }
    Ok((
        median(&mut samples),
        rule_slots / transitions.max(1),
        changed / transitions.max(1),
        samples,
    ))
}

fn median(v: &mut [f64]) -> f64 {
    if v.is_empty() {
        return f64::NAN;
    }
    v.sort_by(|a, b| a.total_cmp(b));
    v[v.len() / 2]
}

pub fn spec_json_intagg(n: usize, batch: usize) -> Result<String> {
    let objs: Vec<String> = (0..n).map(|i| format!("s{i}")).collect();
    let mut effects = Vec::with_capacity(batch.min(n));
    for i in 0..batch.min(n) {
        effects.push(json!({
            "target":"hits","index":format!("s{i}"),
            "value":format!("hits(s{i}) + 1")
        }));
        effects.push(json!({
            "target":"load","index":format!("s{i}"),
            "value":format!("load(s{i}) + 1.0")
        }));
    }
    let spec = json!({
        "name": format!("bench_int_n{n}_b{batch}"),
        "types": {"Svc": objs},
        "variables": [
            {"name":"load","kind":"state","type":"real","entity":"Svc","default":1.0,"min":0.0},
            {"name":"slots","kind":"state","type":"int","entity":"Svc","default":8,"min":1,"max":1000000},
            {"name":"hits","kind":"state","type":"int","entity":"Svc","default":0,"min":0,"max":1000000000},
            {"name":"headroom","kind":"derived","type":"real","entity":"Svc","default":0.0},
            {"name":"total_hits","kind":"derived","type":"int","default":0,"min":0}
        ],
        "rules": [
            {"target":"headroom","foreach":"Svc","expr":"slots(?x) - load(?x)"},
            {"target":"total_hits","expr":"sum(?x in Svc, hits(?x))"}
        ],
        "actions": [
            {"name":"batch","params":[],"effects":effects,"cost":1.0}
        ],
        "invariants": ["hits(s0) >= 0"],
        "reward": "total_hits",
        "horizon": 10000,
        "discount": 1.0
    });
    Ok(spec.to_string())
}

fn run_case_with(
    prog: &Program,
    compile_ms: f64,
    n: usize,
    batch: usize,
    global: bool,
    steps: usize,
    reps: usize,
) -> Result<serde_json::Value> {
    let (ref_ms, ref_changed, _) = time_ref(prog, steps, reps)?;
    let (inc_ms, inc_rule_slots, inc_changed, _) = time_inc(prog, steps, reps)?;

    // fork vs full-copy latency
    let init = IncrementalExecutor::new(prog).initial_state()?;
    let forks = 2000;
    let t0 = Instant::now();
    for _ in 0..forks {
        black_box(init.fork());
    }
    let fork_us = t0.elapsed().as_secs_f64() * 1e6 / forks as f64;
    let t0 = Instant::now();
    for _ in 0..forks {
        black_box(init.to_vec());
    }
    let copy_us = t0.elapsed().as_secs_f64() * 1e6 / forks as f64;

    // branch memory sharing
    let branches = 512usize;
    let mut branch_states = Vec::with_capacity(branches);
    for i in 0..branches {
        let mut b = init.fork();
        b.set(i % n.max(1), Value::Int((i as i64) + 1000));
        branch_states.push(b);
    }
    let unique = State::unique_heap_bytes(&branch_states);
    let naive = init.logical_bytes() * branches;
    let reduction = 1.0 - (unique as f64 / naive.max(1) as f64);

    Ok(json!({
        "n_entities": n,
        "batch": batch,
        "global_coupling": global,
        "slots": prog.slots,
        "compile_ms": compile_ms,
        "steps_per_sample": steps,
        "reps": reps,
        "ref_ms_per_step": ref_ms,
        "inc_ms_per_step": inc_ms,
        "speedup": ref_ms / inc_ms,
        "ref_transitions_per_sec": 1000.0 / ref_ms,
        "inc_transitions_per_sec": 1000.0 / inc_ms,
        "ref_changed_slots_per_step": ref_changed,
        "inc_changed_slots_per_step": inc_changed,
        "inc_rule_slots_per_step": inc_rule_slots,
        "fork_us": fork_us,
        "full_copy_us": copy_us,
        "fork_vs_copy": copy_us / fork_us.max(1e-9),
        "branches": branches,
        "branch_unique_bytes": unique,
        "branch_naive_bytes": naive,
        "branch_memory_reduction": reduction,
    }))
}

pub fn run_case(n: usize, batch: usize, global: bool, steps: usize, reps: usize) -> Result<serde_json::Value> {
    let (prog, compile_ms) = compile(n, batch, global)?;
    run_case_with(&prog, compile_ms, n, batch, global, steps, reps)
}

pub fn run_case_intagg(n: usize, batch: usize, steps: usize, reps: usize) -> Result<serde_json::Value> {
    let text = spec_json_intagg(n, batch)?;
    let spec = DomainSpec::from_json_str(&text)?;
    let t0 = Instant::now();
    let prog = Program::compile(&spec)?;
    let compile_ms = t0.elapsed().as_secs_f64() * 1000.0;
    run_case_with(&prog, compile_ms, n, batch, true, steps, reps)
}

pub fn run_suite_int(sizes: &[usize], batches: &[usize], reps: usize) -> Result<Vec<serde_json::Value>> {
    let mut out = Vec::new();
    for &n in sizes {
        for &k in batches {
            if k > n {
                continue;
            }
            let steps = (2_000_000 / n).clamp(50, 2000);
            out.push(run_case_intagg(n, k, steps, reps)?);
        }
    }
    Ok(out)
}

/// Controlled ablation of adaptive execution and direct per-object scheduling.
pub fn run_spec_transition(
    prog: &Program,
    action_label: &str,
    steps: usize,
    reps: usize,
) -> Result<serde_json::Value> {
    let action = prog.find_action_by_label(action_label)?;
    let exec = IncrementalExecutor::new(prog);
    let init = exec.initial_state()?;
    for _ in 0..steps.min(50) {
        black_box(exec.step(&init, action)?);
    }
    let mut samples = Vec::with_capacity(reps);
    let mut slots = 0usize;
    for _ in 0..reps {
        let t0 = Instant::now();
        for _ in 0..steps {
            let o = exec.step(&init, action)?;
            slots += o.rule_slots_evaluated;
            black_box(o);
        }
        samples.push(t0.elapsed().as_secs_f64() * 1000.0 / steps as f64);
    }
    let ms = median(&mut samples);
    Ok(json!({
        "action": action.label,
        "steps": steps,
        "reps": reps,
        "us_per_step": ms * 1000.0,
        "transitions_per_sec": 1000.0 / ms,
        "rule_slots_per_step": slots / (steps * reps).max(1),
    }))
}

pub fn run_ablation(
    sizes: &[usize],
    batches: &[usize],
    reps: usize,
) -> Result<Vec<serde_json::Value>> {
    let variants: [(&str, bool, bool); 4] = [
        ("all", true, true),
        ("no_adaptive", false, true),
        ("no_direct", true, false),
        ("neither", false, false),
    ];
    let mut out = Vec::new();
    for &global in &[false, true] {
        for &n in sizes {
            for &k in batches {
                if k > n {
                    continue;
                }
                let steps = (2_000_000 / n).clamp(50, 2000);
                let (prog, compile_ms) = compile(n, k, global)?;
                let (ref_ms, _, _) = time_ref(&prog, steps, reps)?;
                let mut row = json!({
                    "n_entities": n,
                    "batch": k,
                    "global": global,
                    "slots": prog.slots,
                    "compile_ms": compile_ms,
                    "ref_ms_per_step": ref_ms,
                    "ref_speedup_baseline": 1.0,
                });
                for (name, adaptive, direct) in variants {
                    let (ms, rule_slots, changed, _) =
                        time_inc_features(&prog, steps, reps, adaptive, direct)?;
                    row[name] = json!({
                        "ms_per_step": ms,
                        "transitions_per_sec": 1000.0 / ms,
                        "speedup_vs_ref": ref_ms / ms,
                        "rule_slots_per_step": rule_slots,
                        "changed_slots_per_step": changed,
                    });
                }
                out.push(row);
            }
        }
    }
    Ok(out)
}

pub fn run_suite(sizes: &[usize], batches: &[usize], global: bool, reps: usize) -> Result<Vec<serde_json::Value>> {
    let mut out = Vec::new();
    for &n in sizes {
        for &k in batches {
            if k > n {
                continue;
            }
            // keep total work bounded as n grows
            let steps = (2_000_000 / n).clamp(50, 2000);
            out.push(run_case(n, k, global, steps, reps)?);
        }
    }
    Ok(out)
}
