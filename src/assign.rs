//! Small native assignment fast path.
//!
//! This is intentionally narrow: it recognizes the frozen Phase 5/7 assignment
//! schema (`assigned`/`used`, actions named `assign_wN_sM`) and solves the
//! one-to-one compatibility problem as bipartite matching, then emits actions
//! in dependency order. Anything outside that shape falls back to general search.

use crate::compile::Program;
use crate::ir::DomainSpec;
use crate::search::{PlanResult, SearchAlgorithm, SearchConfig};
use crate::Result;
use std::collections::HashMap;
use std::time::Instant;

pub(crate) type Edge = (usize, usize); // slot and original action ID

struct AssignShape {
    deps: Vec<Vec<usize>>,
    allowed: Vec<Vec<Edge>>,
}

fn index(text: &str, prefix: &str) -> Option<usize> {
    let digits = text.strip_prefix(prefix)?;
    if digits.len() > 1 && digits.starts_with('0') || !digits.as_bytes().first()?.is_ascii_digit() {
        return None;
    }
    digits.parse().ok()
}

// Every omitted action must be fully validated here. Only canonical, parameter-free
// writes to two initially empty boolean arrays permit the matching proof.
fn shape(spec: &DomainSpec) -> Option<AssignShape> {
    let ws = spec.types.get("W")?;
    let ss = spec.types.get("S")?;
    if ws.is_empty()
        || ss.is_empty()
        || spec.types.len() != 2
        || spec.variables.len() != 2
        || !spec.rules.is_empty()
        || !spec.invariants.is_empty()
        || !spec.terminations.is_empty()
        || !spec.enums.is_empty()
        || !spec.constants.is_empty()
        || spec.goal.as_deref() != Some("forall(?w in W, assigned(?w))")
        || spec.heuristic.is_some()
        || !matches!(spec.reward.as_deref(), None | Some("0.0"))
        || spec.discount != 1.0
        || spec.name.trim().is_empty()
    {
        return None;
    }
    for (v, (name, axis)) in spec
        .variables
        .iter()
        .zip([("assigned", "W"), ("used", "S")])
    {
        if v.name != name
            || v.entity.as_deref() != Some(axis)
            || v.ty != "bool"
            || v.unmodeled
            || !matches!(v.kind.as_deref(), None | Some("state"))
            || !matches!(v.init.as_deref(), None | Some("false"))
            || v.default
                .as_ref()
                .is_some_and(|d| d.as_bool() != Some(false))
            || v.min.is_some()
            || v.max.is_some()
        {
            return None;
        }
    }
    if ws.iter().enumerate().any(|(i, w)| index(w, "w") != Some(i)) {
        return None;
    }
    let mut slots = HashMap::new();
    for (i, s) in ss.iter().enumerate() {
        index(s, "s")?;
        slots.insert(s.as_str(), i);
    }
    if slots.len() != ss.len() {
        return None;
    }
    let mut allowed = vec![Vec::new(); ws.len()];
    let mut deps = vec![Vec::new(); ws.len()];
    let mut first: Vec<Option<&[String]>> = vec![None; ws.len()];
    let mut last = vec![None; ss.len()];
    for (id, a) in spec.actions.iter().enumerate() {
        let (work, slot) = a.name.strip_prefix("assign_")?.split_once('_')?;
        let w = index(work, "w")?;
        let s = *slots.get(slot)?;
        if ws.get(w)? != work
            || !a.params.is_empty()
            || a.cost != 1.0
            || a.unmodeled
            || !a.requires.is_empty()
            || a.effects.len() != 2
            || a.pre
                .first()?
                .strip_prefix("!assigned(")?
                .strip_suffix(')')?
                != work
            || a.pre.get(1)?.strip_prefix("!used(")?.strip_suffix(')')? != slot
        {
            return None;
        }
        for (e, (name, obj)) in a.effects.iter().zip([("assigned", work), ("used", slot)]) {
            if e.target != name || e.index.as_deref() != Some(obj) || e.value != "true" {
                return None;
            }
        }
        let constraints = &a.pre[2..];
        if let Some(previous) = first[w] {
            if previous != constraints {
                return None;
            }
        } else {
            first[w] = Some(constraints);
            for pre in constraints {
                let parent = index(pre.strip_suffix(')')?, "assigned(w")?;
                ws.get(parent)?;
                deps[w].push(parent);
            }
        }
        // Require grouped, duplicate-free edges for unambiguous original IDs.
        if last[s].is_some_and(|prev| prev >= w) {
            return None;
        }
        last[s] = Some(w);
        allowed[w].push((s, id));
    }
    Some(AssignShape { deps, allowed })
}

pub(crate) fn matching(n: usize, allowed: &[Vec<Edge>]) -> Option<Vec<usize>> {
    let slots = allowed
        .iter()
        .flatten()
        .map(|&(s, _)| s + 1)
        .max()
        .unwrap_or(0);
    if slots < n {
        return None;
    }
    let mut owner: Vec<Option<usize>> = vec![None; slots];
    let mut choice = vec![usize::MAX; n];
    let mut via = vec![None; slots];
    let mut pending = Vec::new();
    for root in 0..n {
        if let Some(&(s, _)) = allowed[root].iter().find(|(s, _)| owner[*s].is_none()) {
            owner[s] = Some(root);
            choice[root] = s;
            continue;
        }
        // Follow alternating edges without recursion. Each occupied slot has
        // exactly one owner, so the predecessor for a slot suffices for replay.
        via.fill(None);
        pending.clear();
        pending.push(root);
        let mut free = 'search: loop {
            let job = pending.pop()?;
            for &(slot, _) in &allowed[job] {
                if via[slot].is_some() {
                    continue;
                }
                via[slot] = Some(job);
                match owner[slot] {
                    None => break 'search slot,
                    Some(next) => pending.push(next),
                }
            }
        };
        loop {
            let job = via[free]?;
            owner[free] = Some(job);
            free = std::mem::replace(&mut choice[job], free);
            if job == root {
                break;
            }
        }
    }
    Some(choice)
}

pub(crate) fn order(
    n: usize,
    deps: &[Vec<usize>],
    choice: &[usize],
    allowed: &[Vec<Edge>],
) -> Option<Vec<usize>> {
    // Explicit postorder stack keeps long prerequisite chains off the call stack.
    let mut color = vec![0u8; n];
    let mut out = Vec::with_capacity(n);
    let mut stack = Vec::new();
    for root in 0..n {
        stack.push((root, false));
        while let Some((w, exit)) = stack.pop() {
            if exit {
                color[w] = 2;
                out.push(allowed[w].iter().find(|e| e.0 == choice[w])?.1);
            } else if color[w] == 1 {
                return None;
            } else if color[w] == 0 {
                color[w] = 1;
                stack.push((w, true));
                stack.extend(deps[w].iter().rev().map(|&p| (p, false)));
            }
        }
    }
    Some(out)
}

pub fn try_plan(
    prog: &Program,
    spec: &DomainSpec,
    cfg: &SearchConfig,
) -> Result<Option<PlanResult>> {
    let result = select(spec, cfg)?;
    if result.is_some()
        && (prog.actions.len() != spec.actions.len()
            || prog
                .actions
                .iter()
                .zip(&spec.actions)
                .any(|(a, b)| a.schema != b.name))
    {
        return Ok(None);
    }
    Ok(result)
}

/// Select original action IDs before grounding. The caller still compiles and
/// verifies the selected sequence using the ordinary transition semantics.
pub fn select(spec: &DomainSpec, cfg: &SearchConfig) -> Result<Option<PlanResult>> {
    if cfg.goal.is_some() {
        return Ok(None);
    }
    let Some(sh) = shape(spec) else {
        return Ok(None);
    };
    if cfg.horizon < sh.allowed.len() {
        return Ok(None);
    }
    let t0 = Instant::now();
    let n = sh.allowed.len();
    let mut result = PlanResult::empty(SearchAlgorithm::Assign, "infeasible", t0);
    result.complete = true;
    if let Some(choice) = matching(n, &sh.allowed) {
        if let Some(actions) = order(n, &sh.deps, &choice, &sh.allowed) {
            result.labels = actions
                .iter()
                .map(|&i| spec.actions[i].name.clone())
                .collect();
            result.actions = actions;
            result.depth = n;
            result.found = true;
            result.termination = "goal".into();
        }
        // Every job is mandatory and every edge for a job has identical
        // prerequisites. A dependency cycle rules out all orderings.
    }
    result.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(Some(result))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn edge(s: usize) -> Edge {
        (s, s)
    }

    #[test]
    fn matching_finds_complete_assignment() {
        let allowed = vec![vec![edge(0), edge(1)], vec![(1, 1)]];
        let m = matching(2, &allowed).expect("matching");
        assert_eq!(m.len(), 2);
        assert_ne!(m[0], m[1]);
    }

    #[test]
    fn matching_reports_deficiency() {
        let allowed = vec![vec![edge(0)], vec![edge(0)]];
        assert!(matching(2, &allowed).is_none());
    }

    #[test]
    fn order_respects_dependencies() {
        let allowed = vec![vec![(0, 0)], vec![(1, 1)]];
        let choice = matching(2, &allowed).unwrap();
        let deps = vec![vec![], vec![0]];
        let out = order(2, &deps, &choice, &allowed).expect("order");
        assert_eq!(out[0], 0);
        assert_eq!(out[1], 1);
    }

    #[test]
    fn exhaustive_three_by_three() {
        for bits in 0..512 {
            let edges: Vec<Vec<Edge>> = (0..3)
                .map(|i| {
                    (0..3)
                        .filter(|j| bits & (1 << (3 * i + j)) != 0)
                        .map(edge)
                        .collect()
                })
                .collect();
            let ok = edges[0].iter().any(|a| {
                edges[1]
                    .iter()
                    .any(|b| edges[2].iter().any(|c| a != b && b != c && a != c))
            });
            let selected = matching(3, &edges);
            assert_eq!(selected.is_some(), ok);
            if let Some(mut slots) = selected {
                assert!(slots
                    .iter()
                    .enumerate()
                    .all(|(i, &s)| edges[i].contains(&edge(s))));
                slots.sort();
                assert_eq!(slots, [0, 1, 2]);
            }
        }
    }

    #[test]
    fn long_alternating_path_and_dependencies() {
        let n = 10000;
        let mut edges: Vec<Vec<_>> = (0..n - 1).map(|i| vec![edge(i), edge(i + 1)]).collect();
        edges.push(vec![edge(0)]);
        let choice = matching(n, &edges).unwrap();
        let mut deps: Vec<_> = (1..n).map(|i| vec![i]).collect();
        deps.push(vec![]);
        assert_eq!(order(n, &deps, &choice, &edges).unwrap().len(), n);
        deps[n - 1].push(0);
        assert!(order(n, &deps, &choice, &edges).is_none());
    }
}
