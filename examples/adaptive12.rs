//! Trusted finite test bridge. Compile once, reset using typed initializers, branch on actions.
use safedecisions::{ir::DomainSpec, session::Session, Program, ReferenceExecutor};
use serde::Deserialize;
use serde_json::json;
use std::{
    io::{self, Read},
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Batch {
    domain: DomainSpec,
    actions: usize,
    states: usize,
    repeats: usize,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    io::stdin().take(1048577).read_to_end(&mut bytes)?;
    if bytes.len() > 1048576 {
        return Err("input limit".into());
    }
    let job: Batch = serde_json::from_slice(&bytes)?;
    if !(1..=16).contains(&job.actions)
        || !(1..=512).contains(&job.states)
        || !(1..=100).contains(&job.repeats)
    {
        return Err("limits".into());
    }
    let start = Instant::now();
    let p = Program::compile(&job.domain)?;
    if p.slots > 8 || p.actions.len() != job.actions + job.states {
        return Err("shape".into());
    }
    let cancel = AtomicBool::new(false);
    let mut s = Session::new(&p, 10000000, start + Duration::from_secs(30), &cancel)?;
    let reference = ReferenceExecutor::new(&p);
    let initial = reference.initial_state()?;
    let mut answers = Vec::new();
    let init = start.elapsed().as_secs_f64();
    for i in 0..job.states {
        s.reset()?;
        s.step(job.actions + i)?;
        let base = reference.step(&initial, &p.actions[job.actions + i])?.next;
        if s.observe().to_vec() != base {
            return Err("initial disagreement".into());
        }
        for j in 0..job.actions {
            let mut b = s.fork()?;
            let result = b.step(j);
            let full = reference.step(&base, &p.actions[j]);
            match (result, full) {
                (Ok(pred), Ok(actual))
                    if actual.next == b.observe().to_vec()
                        && actual.invariants == pred.invariants =>
                {
                    answers.push(Some(actual.next));
                }
                (Err(e), Err(f))
                    if e.to_string() == f.to_string()
                        && matches!(e, safedecisions::EngineError::ActionRejected { .. }) =>
                {
                    answers.push(None)
                }
                _ => return Err("step disagreement or unsupported error".into()),
            }
        }
    }
    let t = Instant::now();
    for _ in 0..job.repeats {
        for i in 0..job.states {
            s.reset()?;
            s.step(job.actions + i)?;
            for j in 0..job.actions {
                let mut child = s.fork()?;
                let ok = match child.step(j) {
                    Ok(pred) => {
                        std::hint::black_box(pred);
                        true
                    }
                    Err(safedecisions::EngineError::ActionRejected { .. }) => false,
                    Err(e) => return Err(e.into()),
                };
                assert_eq!(ok, answers[i * job.actions + j].is_some());
            }
        }
    }
    println!(
        "{}",
        json!({"warm_s":t.elapsed().as_secs_f64(),"init_s":init,"answers":answers})
    );
    Ok(())
}
