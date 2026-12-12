//! Small native assignment fast path.
//!
//! This is intentionally narrow: it recognizes the frozen Phase 5 assignment
//! schema (`assigned`/`used`, actions named `assign_wN_sM`) and solves the
//! one-to-one compatibility problem as bipartite matching, then emits actions
//! in dependency order. Anything outside that shape falls back to general search.

use crate::compile::Program;
use crate::ir::DomainSpec;
use crate::search::{PlanResult, SearchAlgorithm, SearchConfig};
use crate::Result;
use std::time::Instant;

struct AssignShape {
    n: usize,
    deps: Vec<Vec<usize>>,
    allowed: Vec<Vec<(usize, String)>>, // (slot, action label)
}

fn parse_label(label: &str) -> Option<(usize, usize)> {
    let rest = label.strip_prefix("assign_w")?;
    let (w, s) = rest.split_once("_s")?;
    Some((w.parse().ok()?, s.parse().ok()?))
}

fn shape(spec: &DomainSpec) -> Option<AssignShape> {
    let names: Vec<&str> = spec.variables.iter().map(|v| v.name.as_str()).collect();
    if names != ["assigned", "used"] {
        return None;
    }
    let mut n = 0usize;
    let mut allowed: Vec<Vec<(usize, String)>> = Vec::new();
    let mut deps: Vec<Vec<usize>> = Vec::new();
    for a in &spec.actions {
        let (w, s) = parse_label(&a.name)?;
        if !a.params.is_empty() {
            return None;
        }
        while allowed.len() <= w {
            allowed.push(Vec::new());
            deps.push(Vec::new());
        }
        n = n.max(w + 1);
        allowed[w].push((s, a.name.clone()));
        for pre in &a.pre {
            if let Some(rest) = pre.strip_prefix("assigned(w") {
                if let Some(num) = rest.strip_suffix(')') {
                    if let Ok(p) = num.parse::<usize>() {
                        deps[w].push(p);
                    }
                }
            }
        }
    }
    if let Some(ws) = spec.types.get("W") {
        n = ws.len();
    }
    if n == 0 || allowed.len() > n {
        return None;
    }
    while allowed.len() < n {
        allowed.push(Vec::new());
        deps.push(Vec::new());
    }
    Some(AssignShape { n, deps, allowed })
}

fn matching(n: usize, allowed: &[Vec<(usize, String)>]) -> Option<Vec<usize>> {
    // slot -> workload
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
        allowed: &[Vec<(usize, String)>],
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

fn order(n: usize, deps: &[Vec<usize>], choice: &[usize], allowed: &[Vec<(usize, String)>])
    -> Option<Vec<String>>
{
    let mut seen = vec![false; n];
    let mut visiting = vec![false; n];
    let mut out = Vec::with_capacity(n);
    fn visit(
        w: usize,
        deps: &[Vec<usize>],
        choice: &[usize],
        allowed: &[Vec<(usize, String)>],
        seen: &mut [bool],
        visiting: &mut [bool],
        out: &mut Vec<String>,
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
        let Some(label) = allowed[w].iter().find(|(x, _)| *x == s).map(|(_, l)| l.clone()) else {
            return false;
        };
        out.push(label);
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
    let Some(sh) = shape(spec) else { return Ok(None) };
    if cfg.horizon < sh.n {
        return Ok(None);
    }
    let t0 = Instant::now();
    let Some(choice) = matching(sh.n, &sh.allowed) else {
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
    let Some(labels) = order(sh.n, &sh.deps, &choice, &sh.allowed) else {
        return Ok(None);
    };
    let mut actions = Vec::with_capacity(labels.len());
    for l in &labels {
        match prog.find_action_by_label(l) {
            Ok(a) => actions.push(a.id),
            Err(_) => return Ok(None),
        }
    }
    Ok(Some(PlanResult {
        found: true,
        algorithm: SearchAlgorithm::Assign,
        actions,
        labels,
        rewards: vec![],
        total_reward: 0.0,
        depth: sh.n,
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

    fn edge(s: usize) -> (usize, String) {
        (s, format!("assign_w0_s{s}"))
    }

    #[test]
    fn matching_finds_complete_assignment() {
        let allowed = vec![vec![edge(0), edge(1)], vec![edge(1)]];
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
        let allowed = vec![vec![(0, "assign_w0_s0".into())], vec![(1, "assign_w1_s1".into())]];
        let choice = matching(2, &allowed).unwrap();
        let deps = vec![vec![], vec![0]];
        let out = order(2, &deps, &choice, &allowed).expect("order");
        assert_eq!(out, vec!["assign_w0_s0".to_string(), "assign_w1_s1".to_string()]);
    }
}
