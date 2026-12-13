use safedecisions::bench;
use safedecisions::compile::Program;
use safedecisions::exec::{IncrementalExecutor, ReferenceExecutor};
use safedecisions::ir::DomainSpec;
use safedecisions::search::{plan, SearchAlgorithm, SearchConfig};
use safedecisions::assign;
use safedecisions::taskgen;
use safedecisions::verify::{self, Verdict};
use safedecisions::{EngineError, Result};
use serde_json::{json, Value as J};
use std::path::Path;

fn usage() -> ! {
    eprintln!(
        "safedecisions â€” compile once, simulate repeatedly, verify before acting\n\
         \n\
         USAGE:\n\
           safedecisions match     <unit-matching-v1.json>\n\
           safedecisions compile   <spec.json>\n\
           safedecisions simulate  <spec.json> [--actions 'a;b'] [--steps N]\n\
           safedecisions plan      <spec.json> [--goal \"expr\"] [--algo bfs|ucs|astar|beam|mcts]\n\
                                   [--horizon N] [--budget N] [--beam N] [--seed N]\n\
           safedecisions verify    <spec.json> --action <label> [--horizon N] [--budget N]\n\
           safedecisions checkplan <spec.json> --actions 'a;b;c'\n\
           safedecisions reach     <spec.json> --forbidden \"expr\" [--horizon N] [--budget N]\n\
           safedecisions compare   <spec.json> --actions 'a;b;c' [--horizon N] [--budget N]\n\
           safedecisions actions   <spec.json> [--simulate]\n\
           safedecisions branch    <spec.json> [--actions 'a;b']\n\
           safedecisions bench     [--sizes 100,1000,10000] [--batch 1,10,100] [--steps N] [--reps N]\n\
           safedecisions ablate    [--sizes N] [--batch N] [--reps N]\n\
           safedecisions benchspec <spec.json> [--action label] [--steps N] [--reps N]\n\
           safedecisions taskgen   [--out DIR]\n\
           safedecisions tasks     [--dir DIR] [--budget N]\n\
         \n\
         Use ';' to separate grounded actions (labels contain commas).\n\
         Add --json for compact machine-readable output on stderr-suppressed runs."
    );
    std::process::exit(2);
}

struct Args {
    positional: Vec<String>,
    flags: std::collections::HashMap<String, String>,
}

impl Args {
    fn parse() -> Args {
        let mut positional = Vec::new();
        let mut flags = std::collections::HashMap::new();
        let mut it = std::env::args().skip(1);
        while let Some(a) = it.next() {
            if let Some(stripped) = a.strip_prefix("--") {
                let (k, v) = match stripped.split_once('=') {
                    Some((k, v)) => (k.to_string(), v.to_string()),
                    None => {
                        let k = stripped.to_string();
                        if matches!(k.as_str(), "json" | "quiet" | "help" | "global") {
                            (k, "true".to_string())
                        } else {
                            (k, it.next().unwrap_or_default())
                        }
                    }
                };
                flags.insert(k, v);
            } else {
                positional.push(a);
            }
        }
        Args { positional, flags }
    }
    fn get(&self, k: &str) -> Option<&str> {
        self.flags.get(k).map(|s| s.as_str())
    }
    fn has(&self, k: &str) -> bool {
        self.flags.contains_key(k)
    }
    fn num(&self, k: &str, default: usize) -> usize {
        self.get(k).and_then(|s| s.parse().ok()).unwrap_or(default)
    }
}

fn load(path: &str) -> Result<(DomainSpec, Program)> {
    let spec = DomainSpec::load(Path::new(path))?;
    let prog = Program::compile(&spec)?;
    Ok((spec, prog))
}

fn parse_list(s: &str) -> Vec<String> {
    s.split(';')
        .map(|x| x.trim().to_string())
        .filter(|x| !x.is_empty())
        .collect()
}

fn ids_for(prog: &Program, labels: &[String]) -> Result<Vec<usize>> {
    labels
        .iter()
        .map(|l| prog.find_action_by_label(l).map(|a| a.id))
        .collect()
}

fn summary(prog: &Program) -> J {
    json!({
        "name": prog.name,
        "version": prog.version,
        "slots": prog.slots,
        "variables": prog.stats.vars,
        "ground_actions": prog.stats.actions,
        "rules": prog.stats.rules,
        "invariants": prog.invariants.len(),
        "terminations": prog.terminations.len(),
        "dependency_levels": prog.stats.levels,
        "max_level_width": prog.stats.max_level_width,
        "dependency_edges": prog.stats.dependency_edges,
        "horizon": prog.horizon,
        "discount": prog.discount,
        "unmodeled": prog.unmodeled,
        "entities": prog.entities,
        "variable_table": prog.vars.iter().map(|v| json!({
            "name": v.name,
            "kind": match v.kind { safedecisions::VarKind::State => "state", safedecisions::VarKind::Derived => "derived" },
            "type": v.ty.name(),
            "entity": v.entity,
            "base": v.base,
            "count": v.n,
            "default": v.default,
            "min": v.min,
            "max": v.max,
            "provenance": v.provenance,
        })).collect::<Vec<_>>(),
        "actions": prog.actions.iter().take(200).map(|a| json!({
            "id": a.id, "label": a.label, "schema": a.schema, "cost": a.cost,
            "preconditions": a.pre.len(), "requires": a.requires.len(),
            "effects": a.effects.len(), "unmodeled": a.unmodeled,
        })).collect::<Vec<_>>(),
    })
}

fn verdict_json(v: &Verdict) -> J {
    json!({
        "verdict": v.kind.as_str(),
        "scope": v.scope,
        "reason": v.reason,
        "counterexample": v.counterexample.iter().map(|c| json!({
            "step": c.step, "action": c.action, "reward": c.reward,
            "state_hash": format!("{:016x}", c.state_hash), "violations": c.violations,
        })).collect::<Vec<_>>(),
        "stats": {
            "states_explored": v.stats.states_explored,
            "transitions": v.stats.transitions,
            "unsafe_successors": v.stats.unsafe_successors,
            "complete": v.stats.complete,
            "depth_reached": v.stats.depth_reached,
            "elapsed_ms": v.stats.elapsed_ms,
        }
    })
}

fn cmd_simulate(prog: &Program, args: &Args) -> Result<J> {
    let exec = ReferenceExecutor::new(prog);
    let mut state = exec.initial_state()?;
    let steps = args.num("steps", 10);
    let actions = args.get("actions").map(parse_list).unwrap_or_default();
    let mut trace = Vec::new();
    for t in 0..steps {
        let action_id = if actions.is_empty() {
            let avail = exec.available_actions(&state)?;
            if avail.is_empty() {
                break;
            }
            avail[0]
        } else {
            let label = &actions[t % actions.len()];
            prog.find_action_by_label(label)?.id
        };
        let action = prog.find_action(action_id)?;
        let outcome = exec.step(&state, action)?;
        let inv_viol: Vec<&str> = outcome
            .invariants
            .iter()
            .filter(|(_, ok)| !ok)
            .map(|(n, _)| n.as_str())
            .collect();
        trace.push(json!({
            "t": t,
            "action": action.label,
            "reward": outcome.reward,
            "terminated": outcome.terminated,
            "changed_slots": outcome.changed_slots.len(),
            "violations": inv_viol,
        }));
        state = outcome.next;
        if outcome.terminated {
            break;
        }
    }
    Ok(json!({
        "steps": trace.len(),
        "trace": trace,
        "final_state": prog.state_to_map(&state),
    }))
}

fn cmd_plan(mut spec: DomainSpec, args: &Args) -> Result<J> {
    use std::time::Instant;
    let begin = Instant::now();
    let algo = args
        .get("algo")
        .and_then(SearchAlgorithm::parse)
        .unwrap_or(SearchAlgorithm::Bfs);
    let horizon = args.num("horizon", spec.horizon.max(1) as usize);
    let budget = args.num("budget", 100_000);
    let cfg = SearchConfig {
        algorithm: algo,
        horizon,
        max_expansions: budget,
        beam_width: args.num("beam", 32),
        seed: args.num("seed", 1) as u64,
        goal: args.get("goal").map(|s| s.to_string()),
        avoid_unsafe: !args.has("allow-unsafe"),
    };
    if spec.actions.len() > 300_000 {
        return Err(EngineError::Unsupported("resource limit: actions".into()));
    }
    let selected = assign::select(&spec, &cfg)?;
    let selection_ms = begin.elapsed().as_secs_f64()*1000.0;
    let compile = Instant::now();
    if let Some(res) = &selected {
        spec.actions = res.actions.iter().map(|&id| spec.actions[id].clone()).collect();
    }
    let prog = Program::compile(&spec)?;
    let compile_ms = compile.elapsed().as_secs_f64()*1000.0;
    let start = IncrementalExecutor::new(&prog).initial_state()?;
    let (res, replay) = if let Some(res) = selected {
        (res, (0..prog.actions.len()).collect())
    } else {
        let res = plan(&prog, &start, &cfg)?;
        let replay = res.actions.clone();
        (res, replay)
    };
    let mut out = json!({
        "timings": {"selection_ms":selection_ms,"compile_ms":compile_ms,"grounded":prog.actions.len()},
        "found": res.found,
        "algorithm": format!("{:?}", res.algorithm).to_lowercase(),
        "plan": res.labels,
        "action_ids": res.actions,
        "rewards": res.rewards,
        "total_reward": res.total_reward,
        "depth": res.depth,
        "expanded": res.expanded,
        "generated": res.generated,
        "candidate_actions":res.candidate_actions.unwrap_or(prog.actions.len()),
        "unique_states": res.unique_states,
        "unsafe_successors_skipped": res.unsafe_successors,
        "step_errors": res.step_errors,
        "complete": res.complete,
        "termination": res.termination,
        "elapsed_ms": res.elapsed_ms,
    });
    if res.found {
        let v = verify::check_plan(&prog, &start, &replay)?;
        out["plan_verification"] = verdict_json(&v);
        out["final_state"] = json!(res.final_state);
    }
    Ok(out)
}

fn cmd_verify(prog: &Program, args: &Args) -> Result<J> {
    let label = args
        .get("action")
        .ok_or_else(|| EngineError::Io("verify requires --action <label>".into()))?;
    let action = prog.find_action_by_label(label)?;
    let start = IncrementalExecutor::new(prog).initial_state()?;
    let horizon = args.num("horizon", 1);
    let budget = args.num("budget", 100_000);
    let v = if horizon <= 1 {
        verify::check_action(prog, &start, action.id)?
    } else {
        verify::check_action_lookahead(prog, &start, action.id, horizon, budget)?
    };
    Ok(verdict_json(&v))
}

fn cmd_checkplan(prog: &Program, args: &Args) -> Result<J> {
    let labels = args
        .get("actions")
        .map(parse_list)
        .ok_or_else(|| EngineError::Io("checkplan requires --actions".into()))?;
    let ids = ids_for(prog, &labels)?;
    let start = IncrementalExecutor::new(prog).initial_state()?;
    let v = verify::check_plan(prog, &start, &ids)?;
    let mut out = verdict_json(&v);
    out["plan"] = json!(labels);
    Ok(out)
}

fn cmd_reach(prog: &Program, args: &Args) -> Result<J> {
    let forbidden = args
        .get("forbidden")
        .ok_or_else(|| EngineError::Io("reach requires --forbidden \"expr\"".into()))?;
    let start = IncrementalExecutor::new(prog).initial_state()?;
    let horizon = args.num("horizon", prog.horizon.max(1) as usize);
    let budget = args.num("budget", 100_000);
    let v = verify::check_reachability(prog, &start, forbidden, horizon, budget)?;
    Ok(verdict_json(&v))
}

fn cmd_compare(prog: &Program, args: &Args) -> Result<J> {
    let labels = args
        .get("actions")
        .map(parse_list)
        .ok_or_else(|| EngineError::Io("compare requires --actions".into()))?;
    let ids = ids_for(prog, &labels)?;
    let start = IncrementalExecutor::new(prog).initial_state()?;
    let horizon = args.num("horizon", 3);
    let budget = args.num("budget", 50_000);
    let cmp = verify::compare(prog, &start, &ids, horizon, budget)?;
    Ok(json!({
        "horizon": horizon,
        "budget": budget,
        "elapsed_ms": cmp.elapsed_ms,
        "alternatives": cmp.alternatives.iter().map(|a| json!({
            "action": a.action,
            "valid": a.valid,
            "immediate_reward": a.immediate_reward,
            "unsafe_now": a.unsafe_now,
            "unsafe_reachable": a.unsafe_reachable,
            "best_reward": if a.best_reward.is_finite() { json!(a.best_reward) } else { J::Null },
            "best_actions": a.best_actions,
            "explored": a.explored,
            "complete": a.complete,
            "note": a.note,
        })).collect::<Vec<_>>(),
    }))
}

fn cmd_branch(prog: &Program, args: &Args) -> Result<J> {
    let exec = IncrementalExecutor::new(prog);
    let start = exec.initial_state()?;
    let ids: Vec<usize> = match args.get("actions") {
        Some(s) => ids_for(prog, &parse_list(s))?,
        None => exec.available_actions(&start)?.into_iter().take(16).collect(),
    };
    let mut states = Vec::new();
    let mut rows = Vec::new();
    for id in ids {
        let action = prog.find_action(id)?;
        let fork = start.fork();
        match exec.step(&fork, action) {
            Ok(o) => {
                let viol: Vec<&str> = o
                    .invariants
                    .iter()
                    .filter(|(_, ok)| !ok)
                    .map(|(n, _)| n.as_str())
                    .collect();
                rows.push(json!({
                    "action": action.label,
                    "reward": o.reward,
                    "state_hash": format!("{:016x}", o.next.hash()),
                    "violations": viol,
                    "changed_slots": o.changed_slots,
                }));
                states.push(o.next);
            }
            Err(e) => rows.push(json!({"action": action.label, "error": e.to_string()})),
        }
    }
    let unique = safedecisions::State::unique_heap_bytes(&states);
    let naive = start.logical_bytes() * states.len().max(1);
    Ok(json!({
        "base_slots": prog.slots,
        "branches": rows,
        "shared_bytes": unique,
        "naive_copy_bytes": naive,
        "memory_reduction": 1.0 - unique as f64 / naive.max(1) as f64,
    }))
}

fn parse_csv(s: &str) -> Vec<String> {
    s.split(',')
        .map(|x| x.trim().to_string())
        .filter(|x| !x.is_empty())
        .collect()
}

fn cmd_bench(args: &Args) -> Result<J> {
    let sizes = args
        .get("sizes")
        .map(parse_csv)
        .unwrap_or_else(|| vec!["100".into(), "1000".into(), "10000".into()])
        .iter()
        .map(|s| s.parse::<usize>())
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| EngineError::Io("invalid --sizes".into()))?;
    let batches = args
        .get("batch")
        .map(parse_csv)
        .unwrap_or_else(|| vec!["1".into(), "10".into(), "100".into()])
        .iter()
        .map(|s| s.parse::<usize>())
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| EngineError::Io("invalid --batch".into()))?;
    let reps = args.num("reps", 5);
    let local = bench::run_suite(&sizes, &batches, false, reps)?;
    let global = bench::run_suite(&sizes, &batches, true, reps)?;
    let global_int = bench::run_suite_int(&sizes, &batches, reps)?;
    Ok(json!({"local": local, "global": global, "global_int": global_int}))
}

fn cmd_tasks(args: &Args) -> Result<J> {
    let dir = args.get("dir").unwrap_or("tasks");
    let budget = args.num("budget", 20_000);
    taskgen::run_dir(Path::new(dir), budget)
}

fn cmd_actions(prog: &Program, args: &Args) -> Result<J> {
    let exec = IncrementalExecutor::new(prog);
    let start = exec.initial_state()?;
    let ids = exec.available_actions(&start)?;
    let simulate = args.has("simulate");
    let base = prog.state_to_map(&start.to_vec());
    let mut rows = Vec::new();
    for id in ids {
        let action = prog.find_action(id)?;
        let mut row = json!({"id": id, "action": action.label});
        if simulate {
            if let Ok(o) = exec.step(&start, action) {
                let map = prog.state_to_map(&o.next.to_vec());
                let mut changed = serde_json::Map::new();
                for (k, v) in &map {
                    if base.get(k) != Some(v) {
                        changed.insert(k.clone(), json!(v));
                    }
                }
                let viol: Vec<&str> = o
                    .invariants
                    .iter()
                    .filter(|(_, ok)| !ok)
                    .map(|(n, _)| n.as_str())
                    .collect();
                row["reward"] = json!(o.reward);
                row["violations"] = json!(viol);
                row["changed"] = J::Object(changed);
            }
        }
        rows.push(row);
    }
    Ok(json!({"available": rows.len(), "actions": rows}))
}

fn cmd_ablate(args: &Args) -> Result<J> {
    let sizes = args
        .get("sizes")
        .map(parse_csv)
        .unwrap_or_else(|| vec!["100".into(), "1000".into(), "10000".into()])
        .iter()
        .map(|s| s.parse::<usize>())
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| EngineError::Io("invalid --sizes".into()))?;
    let batches = args
        .get("batch")
        .map(parse_csv)
        .unwrap_or_else(|| vec!["1".into(), "10".into(), "100".into()])
        .iter()
        .map(|s| s.parse::<usize>())
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| EngineError::Io("invalid --batch".into()))?;
    let reps = args.num("reps", 5);
    Ok(json!({"ablation": bench::run_ablation(&sizes, &batches, reps)?}))
}

fn cmd_benchspec(args: &Args) -> Result<J> {
    let path = args
        .positional
        .get(1)
        .ok_or_else(|| EngineError::Io("missing spec path".into()))?;
    let spec = DomainSpec::load(Path::new(path))?;
    let t0 = std::time::Instant::now();
    let prog = Program::compile(&spec)?;
    let compile_ms = t0.elapsed().as_secs_f64() * 1000.0;
    let exec = IncrementalExecutor::new(&prog);
    let init = exec.initial_state()?;
    let label = match args.get("action") {
        Some(l) => l.to_string(),
        None => {
            let avail = exec.available_actions(&init)?;
            let id = *avail
                .first()
                .ok_or_else(|| EngineError::Internal("no applicable action".into()))?;
            prog.find_action(id)?.label.clone()
        }
    };
    let steps = args.num("steps", 2000);
    let reps = args.num("reps", 5);
    let mut out = bench::run_spec_transition(&prog, &label, steps, reps)?;
    out["name"] = json!(prog.name);
    out["slots"] = json!(prog.slots);
    out["compile_ms"] = json!(compile_ms);
    Ok(out)
}

fn run() -> Result<i32> {
    let args = Args::parse();
    if args.has("help") || args.positional.is_empty() {
        usage();
    }
    let cmd = args.positional[0].as_str();
    let out: J = match cmd {
        "match" => {
            use std::io::Read;
            if args.positional.len() != 2 || !args.flags.is_empty() {
                return Err(EngineError::Unsupported("match takes one v1 file".into()));
            }
            let mut data = Vec::new();
            std::fs::File::open(&args.positional[1])
                .and_then(|f| f.take((4 << 20) + 1).read_to_end(&mut data))
                .map_err(|e| EngineError::Io(e.to_string()))?;
            let begin = std::time::Instant::now();
            let problem = safedecisions::compact::Assignment::parse(&data)?;
            let load_ms = begin.elapsed().as_secs_f64()*1000.;
            let mut result = problem.solve()?;
            result["timings"] = json!({"decode_validate_compile_ms":load_ms,"grounded":0});
            result
        }
        "compile" | "inspect" => {
            let path = args
                .positional
                .get(1)
                .ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_spec, prog) = load(path)?;
            if args.has("json") {
                summary(&prog)
            } else {
                println!("compiled '{}' v{}", prog.name, prog.version);
                println!(
                    "  {} variables, {} slots, {} grounded actions, {} rules, {} invariants",
                    prog.stats.vars, prog.slots, prog.stats.actions, prog.stats.rules, prog.invariants.len()
                );
                println!(
                    "  dependency levels: {} (max width {}), edges: {}",
                    prog.stats.levels, prog.stats.max_level_width, prog.stats.dependency_edges
                );
                if prog.unmodeled {
                    println!("  WARNING: model contains unmodeled elements; verification returns UNKNOWN");
                }
                return Ok(0);
            }
        }
        "simulate" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_simulate(&prog, &args)?
        }
        "plan" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let t = std::time::Instant::now();
            let spec = DomainSpec::load(Path::new(path))?;
            let load_ms = t.elapsed().as_secs_f64()*1000.0;
            let mut result = cmd_plan(spec, &args)?;
            result["timings"]["load_ms"] = json!(load_ms);
            result
        }
        "verify" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_verify(&prog, &args)?
        }
        "checkplan" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_checkplan(&prog, &args)?
        }
        "reach" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_reach(&prog, &args)?
        }
        "compare" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_compare(&prog, &args)?
        }
        "actions" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_actions(&prog, &args)?
        }
        "branch" => {
            let path = args.positional.get(1).ok_or_else(|| EngineError::Io("missing spec path".into()))?;
            let (_s, prog) = load(path)?;
            cmd_branch(&prog, &args)?
        }
        "bench" => cmd_bench(&args)?,
        "ablate" => cmd_ablate(&args)?,
        "benchspec" => cmd_benchspec(&args)?,
        "taskgen" => {
            let dir = args.get("out").unwrap_or("tasks");
            let files = taskgen::generate(Path::new(dir))?;
            json!({"generated": files.len(), "dir": dir})
        }
        "tasks" => cmd_tasks(&args)?,
        other => {
            eprintln!("unknown command '{other}'");
            usage();
        }
    };
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
    Ok(0)
}

fn main() {
    match run() {
        Ok(code) => std::process::exit(code),
        Err(e) => {
            eprintln!("error: {e}");
            std::process::exit(1);
        }
    }
}
