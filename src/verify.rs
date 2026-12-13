//! Formal-style safety verification over the modeled transition system.
//!
//! SAFE is only returned when the requested property was verified for the
//! declared scope (specific action, specific plan, or every modeled
//! continuation within a horizon) and the search completed. Budget exhaustion,
//! unmodeled elements, and evaluation errors return UNKNOWN. UNSAFE always
//! carries a concrete counterexample trace.

use crate::compile::Program;
use crate::exec::IncrementalExecutor;
use crate::expr::CExpr;
use crate::state::State;
use crate::{EngineError, Result};
use std::collections::{HashMap, VecDeque};
use std::time::Instant;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum VerdictKind {
    Safe,
    Unsafe,
    Unknown,
}

impl VerdictKind {
    pub fn as_str(&self) -> &'static str {
        match self {
            VerdictKind::Safe => "SAFE",
            VerdictKind::Unsafe => "UNSAFE",
            VerdictKind::Unknown => "UNKNOWN",
        }
    }
}

#[derive(Clone, Debug)]
pub struct CounterStep {
    pub step: usize,
    pub action: String,
    pub reward: f64,
    pub state_hash: u64,
    pub violations: Vec<String>,
}

#[derive(Clone, Debug, Default)]
pub struct VerifyStats {
    pub states_explored: usize,
    pub transitions: usize,
    pub unsafe_successors: usize,
    pub complete: bool,
    pub depth_reached: usize,
    pub elapsed_ms: f64,
}

#[derive(Clone, Debug)]
pub struct Verdict {
    pub kind: VerdictKind,
    pub scope: String,
    pub reason: String,
    pub counterexample: Vec<CounterStep>,
    pub stats: VerifyStats,
}

impl Verdict {
    fn safe(scope: &str, reason: &str, stats: VerifyStats) -> Verdict {
        Verdict {
            kind: VerdictKind::Safe,
            scope: scope.to_string(),
            reason: reason.to_string(),
            counterexample: Vec::new(),
            stats,
        }
    }
    fn unsafe_(
        scope: &str,
        reason: &str,
        cex: Vec<CounterStep>,
        stats: VerifyStats,
    ) -> Verdict {
        Verdict {
            kind: VerdictKind::Unsafe,
            scope: scope.to_string(),
            reason: reason.to_string(),
            counterexample: cex,
            stats,
        }
    }
    fn unknown(scope: &str, reason: &str, stats: VerifyStats) -> Verdict {
        Verdict {
            kind: VerdictKind::Unknown,
            scope: scope.to_string(),
            reason: reason.to_string(),
            counterexample: Vec::new(),
            stats,
        }
    }
}

fn violations_of(inv: &[(String, bool)]) -> Vec<String> {
    inv.iter()
        .filter(|(_, ok)| !ok)
        .map(|(n, _)| n.clone())
        .collect()
}

fn is_unmodeled(prog: &Program) -> bool {
    prog.unmodeled || prog.has_unmodeled_action
}

/// Atomic pre-flight verification of one action in the current state.
pub fn check_action(prog: &Program, start: &State, action_id: usize) -> Result<Verdict> {
    let mut verdict = check_plan(prog, start, &[action_id])?;
    verdict.scope = "action".into();
    Ok(verdict)
}

fn initial_violation(prog: &Program, start: &State, scope: &str) -> Result<Option<Verdict>> {
    for inv in &prog.invariants {
        if !prog.eval_bool_read(&inv.expr, start)? {
            let step = CounterStep {
                step: 0, action: "<initial>".into(), reward: 0.0,
                state_hash: start.hash(), violations: vec![inv.name.clone()],
            };
            return Ok(Some(Verdict::unsafe_(
                scope, "initial invariant violation", vec![step],
                VerifyStats { complete: true, ..Default::default() },
            )));
        }
    }
    Ok(None)
}

/// Verify a specific proposed plan.
pub fn check_plan(prog: &Program, start: &State, actions: &[usize]) -> Result<Verdict> {
    if let Some(v) = initial_violation(prog, start, "plan")? {
        return Ok(v);
    }
    let t0 = Instant::now();
    let mut stats = VerifyStats::default();
    let exec = IncrementalExecutor::new(prog);
    let mut state = start.fork();
    let mut trace: Vec<CounterStep> = Vec::new();

    for (i, &aid) in actions.iter().enumerate() {
        let action = prog.find_action(aid)?;
        if action.unmodeled {
            stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
            return Ok(Verdict::unknown(
                "plan",
                "plan contains an unmodeled action",
                stats,
            ));
        }
        stats.depth_reached = i + 1;
        let outcome = match exec.step(&state, action) {
            Ok(o) => o,
            Err(EngineError::ActionRejected { reason, .. }) => {
                stats.complete = true;
                stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
                trace.push(CounterStep {
                    step: i, action: action.label.clone(), reward: 0.0,
                    state_hash: state.hash(), violations: vec![reason.clone()],
                });
                return Ok(Verdict::unsafe_(
                    "plan", &format!("step {i} is not permitted: {reason}"), trace, stats,
                ));
            }
            Err(e) => {
                stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
                return Ok(Verdict::unknown(
                    "plan",
                    &format!("step {i} could not be evaluated: {e}"),
                    stats,
                ));
            }
        };
        stats.transitions += 1;
        stats.states_explored += 1;
        let viol = violations_of(&outcome.invariants);
        trace.push(CounterStep {
            step: i,
            action: action.label.clone(),
            reward: outcome.reward,
            state_hash: outcome.next.hash(),
            violations: viol.clone(),
        });
        if !viol.is_empty() {
            stats.complete = true;
            stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
            return Ok(Verdict::unsafe_(
                "plan",
                &format!("step {i} violates a state invariant"),
                trace,
                stats,
            ));
        }
        state = outcome.next;
        if outcome.terminated && i + 1 < actions.len() {
            stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
            return Ok(Verdict::unsafe_(
                "plan", "plan contains actions after termination", trace, stats,
            ));
        }
    }
    if is_unmodeled(prog) {
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unknown(
            "plan",
            "the model contains unmodeled elements",
            stats,
        ));
    }
    stats.complete = true;
    stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(Verdict::safe(
        "plan",
        "every step is permitted and all invariants hold along the plan",
        stats,
    ))
}

/// Verify that executing `first_action` and then every modeled continuation up
/// to `horizon` stays safe. Returns UNSAFE on the first reachable violation,
/// UNKNOWN if the budget or model coverage is insufficient, and SAFE only when
/// the reachable set within the horizon was exhaustively checked.
pub fn check_action_lookahead(
    prog: &Program,
    start: &State,
    first_action: usize,
    horizon: usize,
    budget: usize,
) -> Result<Verdict> {
    if let Some(v) = initial_violation(prog, start, "lookahead")? {
        return Ok(v);
    }
    let t0 = Instant::now();
    let mut stats = VerifyStats::default();
    let exec = IncrementalExecutor::new(prog);
    if is_unmodeled(prog) {
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unknown(
            "lookahead",
            "the model contains unmodeled elements; exhaustive continuation safety cannot be certified",
            stats,
        ));
    }
    let action = prog.find_action(first_action)?;
    if let Err(EngineError::ActionRejected { reason, .. }) = exec.check_action(start, action) {
        let cex = vec![CounterStep {
            step: 0,
            action: action.label.clone(),
            reward: 0.0,
            state_hash: start.hash(),
            violations: vec![format!("not permitted: {reason}")],
        }];
        stats.complete = true;
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unsafe_(
            "lookahead",
            "the proposed action is not permitted",
            cex,
            stats,
        ));
    }
    let outcome = match exec.step(start, action) {
        Ok(o) => o,
        Err(e) => {
            stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
            return Ok(Verdict::unknown(
                "lookahead",
                &format!("the proposed action could not be evaluated: {e}"),
                stats,
            ));
        }
    };
    stats.transitions = 1;
    stats.states_explored = 1;
    stats.depth_reached = 1;
    let first = CounterStep {
        step: 0,
        action: action.label.clone(),
        reward: outcome.reward,
        state_hash: outcome.next.hash(),
        violations: violations_of(&outcome.invariants),
    };
    if !first.violations.is_empty() {
        stats.complete = true;
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unsafe_(
            "lookahead",
            "the proposed action immediately violates a state invariant",
            vec![first],
            stats,
        ));
    }
    if horizon <= 1 || outcome.terminated {
        stats.complete = true;
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::safe(
            "lookahead",
            "the proposed action is safe for the requested one-step horizon",
            stats,
        ));
    }
    let mut verdict = explore(
        prog,
        &exec,
        outcome.next,
        Some(first),
        1,
        horizon,
        budget,
        None,
        true,
        &mut stats,
    )?;
    verdict.scope = "lookahead".into();
    verdict.stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(verdict)
}

/// Bounded reachability of a forbidden condition over all modeled actions.
pub fn check_reachability(
    prog: &Program,
    start: &State,
    forbidden_src: &str,
    horizon: usize,
    budget: usize,
) -> Result<Verdict> {
    let t0 = Instant::now();
    let mut stats = VerifyStats::default();
    let exec = IncrementalExecutor::new(prog);
    if is_unmodeled(prog) {
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unknown(
            "reachability",
            "the model contains unmodeled elements",
            stats,
        ));
    }
    let (forbidden, ty) = prog.compile_expr_str(forbidden_src)?;
    if ty != crate::expr::Ty::Bool {
        return Err(EngineError::Type("forbidden condition must be bool".into()));
    }
    if prog.eval_bool_read(&forbidden, start)? {
        stats.complete = true;
        stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        return Ok(Verdict::unsafe_(
            "reachability",
            "the forbidden condition already holds in the initial state",
            vec![CounterStep {
                step: 0,
                action: "<initial>".into(),
                reward: 0.0,
                state_hash: start.hash(),
                violations: vec!["forbidden condition".into()],
            }],
            stats,
        ));
    }
    let verdict = explore(
        prog,
        &exec,
        start.fork(),
        None,
        0,
        horizon,
        budget,
        Some(&forbidden),
        false,
        &mut stats,
    )?;
    let mut v = verdict;
    v.scope = "reachability".into();
    v.stats.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(v)
}

#[allow(clippy::too_many_arguments)]
fn explore(
    prog: &Program,
    exec: &IncrementalExecutor<'_>,
    start: State,
    start_trace: Option<CounterStep>,
    start_depth: usize,
    horizon: usize,
    budget: usize,
    forbidden: Option<&CExpr>,
    violate_on_invariant: bool,
    stats: &mut VerifyStats,
) -> Result<Verdict> {
    let mut trace0: Vec<CounterStep> = Vec::new();
    if let Some(t) = start_trace {
        trace0.push(t);
    }
    let mut visited: HashMap<u64, Vec<State>> = HashMap::new();
    visited
        .entry(start.hash())
        .or_default()
        .push(start.fork());
    let mut queue: VecDeque<(State, Vec<CounterStep>, usize)> = VecDeque::new();
    queue.push_back((start, trace0, start_depth));
    let mut exhausted = true;

    while let Some((state, trace, depth)) = queue.pop_front() {
        if depth >= horizon {
            continue;
        }
        if stats.states_explored >= budget {
            exhausted = false;
            break;
        }
        stats.states_explored += 1;
        stats.depth_reached = stats.depth_reached.max(depth);
        let acts = match exec.available_actions(&state) {
            Ok(a) => a,
            Err(e) => {
                stats.complete = false;
                return Ok(Verdict::unknown(
                    "exhaustive",
                    &format!("action applicability could not be evaluated: {e}"),
                    stats.clone(),
                ));
            }
        };
        for aid in acts {
            if stats.transitions >= 2_000_000 {
                return Ok(Verdict::unknown("exhaustive", "candidate limit", stats.clone()));
            }
            let action = prog.find_action(aid)?;
            let outcome = match exec.step(&state, action) {
                Ok(o) => o,
                Err(e) => {
                    stats.complete = false;
                    return Ok(Verdict::unknown(
                        "exhaustive",
                        &format!("a reachable transition could not be evaluated: {e}"),
                        stats.clone(),
                    ));
                }
            };
            stats.transitions += 1;
            let viol = violations_of(&outcome.invariants);
            let mut next_trace = trace.clone();
            next_trace.push(CounterStep {
                step: depth,
                action: action.label.clone(),
                reward: outcome.reward,
                state_hash: outcome.next.hash(),
                violations: viol.clone(),
            });
            // A terminal state is reachable even though it cannot be expanded.
            if let Some(expr) = forbidden {
                if prog.eval_bool_read(expr, &outcome.next)? {
                    stats.complete = true;
                    stats.depth_reached = depth + 1;
                    next_trace.last_mut().unwrap().violations.push("forbidden condition".into());
                    return Ok(Verdict::unsafe_(
                        "reachability", "forbidden condition reached", next_trace, stats.clone(),
                    ));
                }
            }
            if violate_on_invariant && !viol.is_empty() {
                stats.unsafe_successors += 1;
                stats.complete = true;
                return Ok(Verdict::unsafe_(
                    "exhaustive",
                    "a reachable action sequence violates a state invariant",
                    next_trace,
                    stats.clone(),
                ));
            }
            let bucket = visited.entry(outcome.next.hash()).or_default();
            if bucket.iter().any(|s| s.same(&outcome.next)) {
                continue;
            }
            bucket.push(outcome.next.fork());
            if !outcome.terminated {
                queue.push_back((outcome.next, next_trace, depth + 1));
            }
        }
    }

    stats.complete = exhausted;
    if exhausted {
        Ok(Verdict::safe(
            "exhaustive",
            "no violation of the requested property was found within the horizon",
            stats.clone(),
        ))
    } else {
        Ok(Verdict::unknown(
            "exhaustive",
            "search budget exhausted before the reachable set was fully explored",
            stats.clone(),
        ))
    }
}

// ------------------------------ comparison ----------------------------------

#[derive(Clone, Debug)]
pub struct AlternativeReport {
    pub action: String,
    pub action_id: usize,
    pub valid: bool,
    pub immediate_reward: f64,
    pub unsafe_now: bool,
    pub unsafe_reachable: bool,
    pub best_reward: f64,
    pub best_actions: Vec<String>,
    pub explored: usize,
    pub complete: bool,
    pub note: String,
}

#[derive(Clone, Debug)]
pub struct CompareResult {
    pub alternatives: Vec<AlternativeReport>,
    pub elapsed_ms: f64,
    pub budget: usize,
}

/// Counterfactual comparison of executing one of several actions, with a
/// bounded best-reward rollout for each alternative. Exact conclusions are
/// marked `complete`; otherwise values are lower bounds under the budget.
pub fn compare(
    prog: &Program,
    start: &State,
    action_ids: &[usize],
    horizon: usize,
    budget: usize,
) -> Result<CompareResult> {
    let t0 = Instant::now();
    let exec = IncrementalExecutor::new(prog);
    let mut alternatives = Vec::new();
    if horizon == 0 || horizon > 10_000 || action_ids.len() > 10_000 {
        return Err(EngineError::Budget("comparison scope".into()));
    }
    let per_action = budget.min(1_000_000) / action_ids.len().max(1);
    let mut remaining = 2_000_000usize;
    let modeled = !is_unmodeled(prog) && initial_violation(prog,start,"compare")?.is_none();
    for &aid in action_ids {
        let action = prog.find_action(aid)?;
        let mut report = AlternativeReport {
            action: action.label.clone(),
            action_id: aid,
            valid: true,
            immediate_reward: 0.0,
            unsafe_now: false,
            unsafe_reachable: false,
            best_reward: f64::NEG_INFINITY,
            best_actions: Vec::new(),
            explored: 0,
            complete: false,
            note: String::new(),
        };
        let outcome = match exec.step(start, action) {
            Ok(o) => o,
            Err(e) => {
                report.valid = false;
                report.note = e.to_string();
                alternatives.push(report);
                continue;
            }
        };
        report.immediate_reward = outcome.reward;
        report.unsafe_now = outcome.invariants.iter().any(|(_, ok)| !ok);
        report.best_reward = outcome.reward;
        report.best_actions = vec![action.label.clone()];
        if horizon > 1 && !report.unsafe_now && !outcome.terminated {
            let (best, path, unsafe_reach, explored, complete) =
                best_rollout(prog, &exec, outcome.next, outcome.reward, horizon - 1, per_action, &mut remaining)?;
            report.best_reward = best;
            report.best_actions.extend(path);
            report.unsafe_reachable = unsafe_reach;
            report.explored = explored;
            report.complete = complete;
        } else {
            report.complete = true;
        }
        report.complete &= modeled;
        if !report.complete {
            report.note = "incomplete scope, budget or transition evaluation".into();
        }
        alternatives.push(report);
    }
    Ok(CompareResult {
        alternatives,
        elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
        budget,
    })
}

fn best_rollout(
    prog: &Program,
    exec: &IncrementalExecutor<'_>,
    start: State,
    initial_reward: f64,
    horizon: usize,
    budget: usize,
    remaining: &mut usize,
) -> Result<(f64, Vec<String>, bool, usize, bool)> {
    struct Item {
        state: State,
        total: f64,
        path: Vec<String>,
        depth: usize,
    }
    let mut best = initial_reward;
    let mut best_path: Vec<String> = Vec::new();
    let mut unsafe_reach = false;
    let mut explored = 0usize;
    let mut complete = true;
    let mut visited: HashMap<u64, Vec<(State, f64)>> = HashMap::new();
    let mut queue: VecDeque<Item> = VecDeque::new();
    queue.push_back(Item {
        state: start,
        total: initial_reward,
        path: Vec::new(),
        depth: 0,
    });
    while let Some(item) = queue.pop_front() {
        if item.depth >= horizon {
            continue;
        }
        if explored >= budget {
            complete = false;
            break;
        }
        explored += 1;
        let acts = exec.available_actions(&item.state)?;
        for aid in acts {
            if *remaining == 0 {
                return Ok((best, best_path, unsafe_reach, explored, false));
            }
            *remaining -= 1;
            let action = prog.find_action(aid)?;
            let outcome = match exec.step(&item.state, action) {
                Ok(o) => o,
                Err(_) => {
                    complete = false;
                    continue;
                }
            };
            if outcome.invariants.iter().any(|(_, ok)| !ok) {
                unsafe_reach = true;
                continue;
            }
            let total = item.total + outcome.reward;
            if !total.is_finite() {
                return Err(EngineError::Overflow("cumulative reward".into()));
            }
            if total > best {
                best = total;
                let mut p = item.path.clone();
                p.push(action.label.clone());
                best_path = p;
            }
            let bucket = visited.entry(outcome.next.hash()).or_default();
            // FIFO guarantees that earlier arrivals have at least as much
            // remaining horizon. Only an equal or higher reward dominates.
            if let Some((_, prior)) = bucket.iter_mut().find(|(s,_)|s.same(&outcome.next)) {
                if *prior >= total { continue; }
                *prior = total;
            } else {
                bucket.push((outcome.next.fork(), total));
            }
            let mut p = item.path.clone();
            p.push(action.label.clone());
            if !outcome.terminated {
                queue.push_back(Item {
                    state: outcome.next,
                    total,
                    path: p,
                    depth: item.depth + 1,
                });
            }
        }
    }
    Ok((best, best_path, unsafe_reach, explored, complete))
}
