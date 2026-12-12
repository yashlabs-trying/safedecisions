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

type Edge = (usize, usize); // slot and original action ID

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

fn matching(n: usize, allowed: &[Vec<Edge>]) -> Option<Vec<usize>> {
    let mut owner: Vec<Option<usize>> = vec![None; 0];
    for e in allowed {
        for (s, _) in e {
            if *s >= owner.len() {
                owner.resize(*s + 1, None);
            }
        }
    }
    fn dfs(
        w: usize,
        allowed: &[Vec<Edge>],
        owner: &mut [Option<usize>],
        seen: &mut [bool],
    ) -> bool {
        for (s, _) in &allowed[w] {
            if seen[*s] {
                continue;
            }
            seen[*s] = true;
            if owner[*s].is_none() || dfs(owner[*s].unwrap(), allowed, owner, seen) {
                owner[*s] = Some(w);
                return true;
            }
        }
        false
    }
    for w in 0..n {
        if let Some((s, _)) = allowed[w].iter().find(|(s, _)| owner[*s].is_none()) {
            owner[*s] = Some(w);
            continue;
        }
        let mut seen = vec![false; owner.len()];
        if !dfs(w, allowed, &mut owner, &mut seen) {
            return None;
        }
    }
    let mut choice = vec![usize::MAX; n];
    for (s, o) in owner.iter().enumerate() {
        if let Some(w) = o {
            choice[*w] = s;
        }
    }
    if choice.iter().any(|x| *x == usize::MAX) {
        None
    } else {
        Some(choice)
    }
}

fn order(
    n: usize,
    deps: &[Vec<usize>],
    choice: &[usize],
    allowed: &[Vec<Edge>],
) -> Option<Vec<usize>> {
    let mut seen = vec![false; n];
    let mut visiting = vec![false; n];
    let mut out = Vec::with_capacity(n);
    fn visit(
        w: usize,
        deps: &[Vec<usize>],
        choice: &[usize],
        allowed: &[Vec<Edge>],
        seen: &mut [bool],
        visiting: &mut [bool],
        out: &mut Vec<usize>,
    ) -> bool {
        if seen[w] {
            return true;
        }
        if visiting[w] {
            return false;
        }
        visiting[w] = true;
        for p in &deps[w] {
            if !visit(*p, deps, choice, allowed, seen, visiting, out) {
                return false;
            }
        }
        let s = choice[w];
        let Some((_, id)) = allowed[w].iter().find(|(x, _)| *x == s) else {
            return false;
        };
        out.push(*id);
        visiting[w] = false;
        seen[w] = true;
        true
    }
    for w in 0..n {
        if !visit(w, deps, choice, allowed, &mut seen, &mut visiting, &mut out) {
            return None;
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
    let Some(choice) = matching(sh.allowed.len(), &sh.allowed) else {
        return Ok(Some(PlanResult {
            found: false,
            algorithm: SearchAlgorithm::Assign,
            actions: vec![],
            labels: vec![],
            rewards: vec![],
            total_reward: 0.0,
            depth: 0,
            expanded: 0,
            generated: 0,
            unique_states: 0,
            unsafe_successors: 0,
            step_errors: 0,
            complete: true,
            termination: "infeasible".to_string(),
            final_state: None,
            elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
        }));
    };
    let Some(ordered) = order(sh.allowed.len(), &sh.deps, &choice, &sh.allowed) else {
        return Ok(None);
    };
    let actions = ordered;
    let labels = actions
        .iter()
        .map(|&i| spec.actions[i].name.clone())
        .collect();
    Ok(Some(PlanResult {
        found: true,
        algorithm: SearchAlgorithm::Assign,
        actions,
        labels,
        rewards: vec![],
        total_reward: 0.0,
        depth: sh.allowed.len(),
        expanded: 0,
        generated: 0,
        unique_states: 0,
        unsafe_successors: 0,
        step_errors: 0,
        complete: true,
        termination: "goal".to_string(),
        final_state: None,
        elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
    }))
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
}
