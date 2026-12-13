//! One-shot stdin bridge for a trusted local host. No execution adapter or daemon.
use safedecisions::{
    ir::DomainSpec, session::Session, EngineError, Program, ReferenceExecutor, Result, State,
};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    io::Read,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Batch {
    version: u32,
    domain: DomainSpec,
    prefix: Vec<usize>,
    alternatives: Vec<Vec<usize>>,
}

fn deltas(before: &State, after: &State) -> Vec<(usize, safedecisions::Value)> {
    (0..before.len())
        .filter(|&i| !before.get(i).identical(&after.get(i)))
        .map(|i| (i, after.get(i)))
        .collect()
}

fn batch() -> Result<Value> {
    let deadline = Instant::now() + Duration::from_secs(5);
    let mut bytes = Vec::new();
    std::io::stdin()
        .take(1048577)
        .read_to_end(&mut bytes)
        .map_err(|e| EngineError::Io(e.to_string()))?;
    if bytes.len() > 1048576 {
        return Err(EngineError::Budget("RESOURCE_EXHAUSTED".into()));
    }
    let b: Batch = serde_json::from_slice(&bytes).map_err(|e| EngineError::Parse(e.to_string()))?;
    if b.version != 1 {
        return Err(EngineError::Unsupported("version".into()));
    }
    let steps = b.prefix.len() + b.alternatives.iter().map(Vec::len).sum::<usize>();
    if b.alternatives.len() > 64 || steps > 4096 || b.domain.actions.len() > 4096 {
        return Err(EngineError::Budget("RESOURCE_EXHAUSTED".into()));
    }
    let p = Program::compile(&b.domain)?;
    if p.slots > 4096
        || p.actions.len() > 4096
        || steps * p.slots > 100000
        || (p.name.len() + p.invariants.len() * 64) * steps > 500000
    {
        return Err(EngineError::Budget("RESOURCE_EXHAUSTED".into()));
    }
    let cancel = AtomicBool::new(false);
    let mut s = Session::new(&p, 20000, deadline, &cancel)?;
    let reference = ReferenceExecutor::new(&p);
    let mut root = reference.initial_state()?;
    let initial = s.observe().fork();
    let advance = |session: &mut Session<'_>,
                   state: &mut Vec<safedecisions::Value>,
                   path: &[usize]|
     -> Result<Value> {
        let start = session.observe().fork();
        let mut evidence = Vec::new();
        let mut cost = 0.;
        for &id in path {
            let prediction = session.step(id)?;
            let actual = reference.step(state, p.find_action(id)?)?;
            if !session.observe().same(&State::from_values(&actual.next))
                || actual.reward.to_bits() != prediction.reward.to_bits()
                || actual.invariants != prediction.invariants
                || actual.terminated != prediction.terminated
            {
                return Err(EngineError::Internal("reference disagreement".into()));
            }
            *state = actual.next;
            cost += prediction.cost;
            if !cost.is_finite() {
                return Err(EngineError::Overflow("cost".into()));
            }
            evidence.push(prediction);
        }
        Ok(json!({"steps":evidence,"effects":deltas(&start,session.observe()),"cost":cost}))
    };
    let prefix = advance(&mut s, &mut root, &b.prefix)?;
    let mut alternatives = Vec::new();
    for ids in &b.alternatives {
        let mut branch = s.fork()?;
        let mut state = root.clone();
        alternatives.push(advance(&mut branch, &mut state, ids)?);
    }
    Ok(
        json!({"version":1,"status":"VERIFIED_SUCCESS","scope":"model only, no optimum certified",
        "initial":initial.to_vec(),"prefix":prefix,"available":s.available()?,"alternatives":alternatives}),
    )
}

fn main() {
    let result = match batch() {
        Ok(v) => v,
        Err(e) => {
            let status = match &e {
                EngineError::Budget(s) if s == "CANCELLED" || s == "TIMEOUT" => s.as_str(),
                EngineError::Budget(_) => "RESOURCE_EXHAUSTED",
                EngineError::Parse(_) | EngineError::Type(_) | EngineError::Unsupported(_) => {
                    "UNSUPPORTED"
                }
                _ => "UNKNOWN",
            };
            json!({"version":1,"status":status})
        }
    };
    let text = result.to_string();
    if text.len() > 4 << 20 {
        println!("{}", json!({"version":1,"status":"RESOURCE_EXHAUSTED"}));
    } else {
        println!("{text}");
    }
}
