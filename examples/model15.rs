//! Local qualification harness only. Accept finite generated IR from the trusted driver.
use safedecisions::{ir::DomainSpec, search, verify, Program, ReferenceExecutor, SearchConfig};
use serde_json::json;
use std::{
    collections::VecDeque,
    io::{self, BufRead, Read, Write},
    time::Instant,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut cache: VecDeque<(String, Program)> = VecDeque::new();
    let mut input = io::stdin().lock();
    for _ in 0..50000 {
        let mut line = String::new();
        if input.by_ref().take(65537).read_line(&mut line)? == 0 {
            break;
        }
        if line.len() > 65536 {
            return Err("payload limit".into());
        }
        let start = Instant::now();
        let hit = cache.iter().position(|(k, _)| k == &line);
        if hit.is_none() {
            let domain: DomainSpec = serde_json::from_str(&line)?;
            let p = Program::compile(&domain)?;
            if p.slots > 12 || p.actions.len() > 16 {
                return Err("model limit".into());
            }
            if cache.len() == 16 {
                cache.pop_front();
            }
            cache.push_back((line, p));
        }
        let p = &cache[hit.unwrap_or(cache.len() - 1)].1;
        let build = start.elapsed().as_nanos();
        let ex = ReferenceExecutor::new(p);
        let mut state = ex.initial_state()?;
        let start_state = safedecisions::IncrementalExecutor::new(p).initial_state()?;
        let plan = search::plan(
            p,
            &start_state,
            &SearchConfig {
                horizon: 12,
                max_expansions: 4096,
                ..Default::default()
            },
        )?;
        let solve = start.elapsed().as_nanos() - build;
        let mut states = vec![state.to_vec()];
        if plan.found {
            if verify::check_plan(p, &start_state, &plan.actions)?.kind != verify::VerdictKind::Safe
            {
                return Err("unsafe".into());
            }
            for &j in &plan.actions {
                state = ex.step(&state, &p.actions[j])?.next;
                states.push(state.to_vec());
            }
        }
        println!(
            "{}",
            json!({"hit":hit.is_some(),"entries":cache.len(),"build_ns":build,"search_ns":solve,"verify_ns":start.elapsed().as_nanos()-build-solve,"found":plan.found,"path":plan.actions,"states":states,"expanded":plan.expanded,"generated":plan.generated,"termination":plan.termination})
        );
        io::stdout().flush()?;
    }
    Ok(())
}
