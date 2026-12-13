use crate::compile::{Action, Program, Rule};
use crate::expr::{AggKind, CExpr};
use crate::state::State;
use crate::value::Value;
use crate::{EngineError, Result};
use std::cell::RefCell;

#[derive(Clone, Debug)]
pub struct StepOutcome {
    pub next: Vec<Value>,
    pub reward: f64,
    pub terminated: bool,
    pub invariants: Vec<(String, bool)>,
    pub changed_slots: Vec<usize>,
}

#[derive(Clone, Debug)]
pub struct StateStep {
    pub next: State,
    pub reward: f64,
    pub terminated: bool,
    pub invariants: Vec<(String, bool)>,
    pub changed_slots: usize,
    pub rules_evaluated: usize,
    pub rule_slots_evaluated: usize,
}

fn dedup(mut v: Vec<usize>) -> Vec<usize> {
    v.sort_unstable();
    v.dedup();
    v
}

impl Program {
    fn permit<S: crate::value::ReadSlot + ?Sized>(&self, state: &S, a: &Action) -> Result<()> {
        for r in &a.requires {
            if !self.eval_bool_read(&r.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("permission requirement {} is not satisfied", r.name),
                });
            }
        }
        for p in &a.pre {
            if !self.eval_bool_read(&p.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("precondition {} is not satisfied", p.name),
                });
            }
        }
        Ok(())
    }

    fn available<S: crate::value::ReadSlot + ?Sized>(&self, state: &S) -> Result<Vec<usize>> {
        self.available_from(state, &self.actions)
    }

    pub(crate) fn available_from<'a, S: crate::value::ReadSlot + ?Sized>(
        &self, state: &S, candidates: impl IntoIterator<Item=&'a Action>,
    ) -> Result<Vec<usize>> {
        let mut out = Vec::new();
        for a in candidates {
            match self.permit(state, a) {
                Ok(()) => out.push(a.id),
                Err(EngineError::ActionRejected { .. }) => {}
                Err(e) => return Err(e),
            }
        }
        Ok(out)
    }
}

/// Reference executor: after applying effects, every rule is evaluated over
/// every object on every step. It is deliberately simple and independent of
/// the incremental scheduler.
pub struct ReferenceExecutor<'a> {
    pub prog: &'a Program,
}

impl<'a> ReferenceExecutor<'a> {
    pub fn new(prog: &'a Program) -> Self {
        ReferenceExecutor { prog }
    }

    pub fn initial_state(&self) -> Result<Vec<Value>> {
        self.prog.initial_state()
    }

    pub fn check_action(&self, state: &[Value], a: &Action) -> Result<()> {
        self.prog.permit(state, a)
    }

    pub fn available_actions(&self, state: &[Value]) -> Result<Vec<usize>> {
        self.prog.available(state)
    }

    pub fn step(&self, state: &[Value], a: &Action) -> Result<StepOutcome> {
        self.check_action(state, a)?;
        let prog = self.prog;
        let mut next = state.to_vec();
        let mut env = vec![0usize; prog.num_binds];
        let mut changed: Vec<usize> = Vec::new();

        // effects are evaluated against the pre-state and applied simultaneously
        let mut writes: Vec<(usize, usize, Value)> = Vec::with_capacity(a.effects.len());
        for eff in &a.effects {
            let raw = eff.expr.eval(state, &mut env)?;
            let v = prog.coerce_var(eff.var, raw)?;
            writes.push((eff.slot, eff.var, v));
        }
        for (slot, _var, v) in writes {
            if !next[slot].identical(&v) {
                next[slot] = v;
                changed.push(slot);
            }
        }

        // full recomputation of every rule in topological order
        for rule in &prog.rules {
            let tvar = &prog.vars[rule.target_var];
            match rule.foreach_bind {
                None => {
                    let raw = rule.expr.eval(next.as_slice(), &mut env)?;
                    let v = prog.coerce_var(rule.target_var, raw)?;
                    let slot = tvar.base;
                    if !next[slot].identical(&v) {
                        next[slot] = v;
                        changed.push(slot);
                    }
                }
                Some(b) => {
                    let b = b as usize;
                    for obj in 0..rule.n {
                        env[b] = obj;
                        let raw = rule.expr.eval(next.as_slice(), &mut env)?;
                        let v = prog.coerce_var(rule.target_var, raw)?;
                        let slot = tvar.base + obj;
                        if !next[slot].identical(&v) {
                            next[slot] = v;
                            changed.push(slot);
                        }
                    }
                }
            }
        }

        let reward = match &prog.reward {
            Some(e) => prog.eval_num_read(e, next.as_slice())?,
            None => 0.0,
        };
        let mut terminated = false;
        for t in &prog.terminations {
            if prog.eval_bool_read(&t.expr, next.as_slice())? {
                terminated = true;
                break;
            }
        }
        let mut invariants = Vec::with_capacity(prog.invariants.len());
        for inv in &prog.invariants {
            let ok = prog.eval_bool_read(&inv.expr, next.as_slice())?;
            invariants.push((inv.name.clone(), ok));
        }

        Ok(StepOutcome {
            next,
            reward,
            terminated,
            invariants,
            changed_slots: dedup(changed),
        })
    }
}

// --------------------------- incremental scratch ----------------------------

pub struct Scratch {
    epoch: u32,
    dirty_slot: Vec<u32>,
    dirty_var: Vec<u32>,
    changed: Vec<usize>,
    env: Vec<usize>,
    objs: Vec<usize>,
    writes: Vec<(usize, usize, Value)>,
}

impl Scratch {
    pub fn new(prog: &Program) -> Scratch {
        Scratch {
            epoch: 0,
            dirty_slot: vec![0; prog.slots],
            dirty_var: vec![0; prog.vars.len()],
            changed: Vec::with_capacity(64),
            env: vec![0; prog.num_binds],
            objs: Vec::with_capacity(64),
            writes: Vec::with_capacity(16),
        }
    }

    fn begin(&mut self) {
        if self.epoch == u32::MAX {
            self.dirty_slot.fill(0);
            self.dirty_var.fill(0);
            self.epoch = 1;
        } else {
            self.epoch += 1;
        }
        self.changed.clear();
    }
    fn mark_slot(&mut self, slot: usize) {
        if self.dirty_slot[slot] != self.epoch {
            self.dirty_slot[slot] = self.epoch;
            self.changed.push(slot);
        }
    }
    fn mark_var(&mut self, var: usize) {
        self.dirty_var[var] = self.epoch;
    }
    fn slot_dirty(&self, slot: usize) -> bool {
        self.dirty_slot[slot] == self.epoch
    }
    fn var_dirty(&self, var: usize) -> bool {
        self.dirty_var[var] == self.epoch
    }
}

fn triggered(rule: &Rule, obj: Option<usize>, sc: &Scratch) -> bool {
    if rule.dep_vars.iter().any(|v| sc.var_dirty(*v)) {
        return true;
    }
    if rule.dep_slots.iter().any(|s| sc.slot_dirty(*s)) {
        return true;
    }
    if let Some(i) = obj {
        for (base, _bind, _n) in &rule.dep_bound {
            if sc.slot_dirty(*base + i) {
                return true;
            }
        }
    }
    false
}

/// Only valid for transitions out of a state known to satisfy all invariants.
/// A changed fixed input or nested aggregate forces full evaluation.
pub(crate) struct Scope {
    vars: Vec<usize>,
    slots: Vec<usize>,
    bases: Vec<usize>,
}

impl Scope {
    pub(crate) fn new(p: &Program, expr: &CExpr) -> Self {
        let (body, bind) = match expr {
            CExpr::Agg { kind: AggKind::Forall, body, bind, .. } => (body.as_ref(), Some(*bind)),
            _ => (expr, None),
        };
        let (mut vars, mut slots, mut bound) = Default::default();
        crate::compile::collect_deps(body, false, bind, &p.slot_var,
            &mut vars, &mut slots, &mut bound);
        Self {
            vars: vars.into_iter().collect(),
            slots: slots.into_iter().collect(),
            bases: bound.into_iter().map(|d| d.0).collect(),
        }
    }

    fn check(&self, p: &Program, expr: &CExpr, next: &State, sc: &mut Scratch) -> Result<bool> {
        if self.vars.iter().any(|&v| sc.var_dirty(v))
            || self.slots.iter().any(|&s| sc.slot_dirty(s)) {
            return expr.eval(next, &mut sc.env)?.as_bool();
        }
        if self.bases.is_empty() {
            return Ok(true);
        }
        let CExpr::Agg { kind: AggKind::Forall, body, bind, n } = expr else {
            return expr.eval(next, &mut sc.env)?.as_bool();
        };
        if sc.changed.len() >= *n / 2 {
            return expr.eval(next, &mut sc.env)?.as_bool();
        }
        sc.objs.clear();
        for &slot in &sc.changed {
            let base = p.vars[p.slot_var[slot]].base;
            if self.bases.contains(&base) {
                sc.objs.push(slot - base);
            }
        }
        // Preserve the original short-circuit order, including evaluation errors.
        sc.objs.sort_unstable();
        sc.objs.dedup();
        for &i in &sc.objs {
            sc.env[*bind as usize] = i;
            if !body.eval(next, &mut sc.env)?.as_bool()? {
                return Ok(false);
            }
        }
        Ok(true)
    }
}

/// Incremental executor with reusable scratch state.
///
/// Dirty tracking uses epoch stamps, so no O(n) clearing is performed per
/// transition. Sparse workloads evaluate only affected rule objects; dense
/// workloads switch to a full-recompute path when at least a quarter of the slots
/// changed (`adaptive`).
pub struct IncrementalExecutor<'a> {
    pub prog: &'a Program,
    pub adaptive: bool,
    pub direct: bool,
    scratch: RefCell<Scratch>,
}

impl<'a> IncrementalExecutor<'a> {
    pub fn new(prog: &'a Program) -> Self {
        Self::with_features(prog, true, true)
    }

    pub fn with_adaptive(prog: &'a Program, adaptive: bool) -> Self {
        Self::with_features(prog, adaptive, true)
    }

    pub fn with_features(prog: &'a Program, adaptive: bool, direct: bool) -> Self {
        IncrementalExecutor {
            prog,
            adaptive,
            direct,
            scratch: RefCell::new(Scratch::new(prog)),
        }
    }

    pub fn initial_state(&self) -> Result<State> {
        Ok(State::from_values(&self.prog.initial_state()?))
    }

    pub fn check_action(&self, state: &State, a: &Action) -> Result<()> {
        self.prog.permit(state, a)
    }

    pub fn available_actions(&self, state: &State) -> Result<Vec<usize>> {
        self.prog.available(state)
    }

    pub fn step(&self, state: &State, a: &Action) -> Result<StateStep> {
        let mut sc = self.scratch.borrow_mut();
        self.step_scratch(state, a, &mut sc, None)
    }

    pub(crate) fn from_verified(&self, state: &State, a: &Action, scopes: &[Scope]) -> Result<StateStep> {
        self.step_scratch(state, a, &mut self.scratch.borrow_mut(), Some(scopes))
    }

    fn step_scratch(&self, state: &State, a: &Action, sc: &mut Scratch, scopes: Option<&[Scope]>) -> Result<StateStep> {
        self.check_action(state, a)?;
        let prog = self.prog;
        sc.begin();
        let mut next = state.fork();

        // effects are evaluated against the pre-state and applied simultaneously
        let writes = std::mem::take(&mut sc.writes);
        {
            let mut writes = writes;
            writes.clear();
            for eff in &a.effects {
                let raw = eff.expr.eval(state, &mut sc.env)?;
                let v = prog.coerce_var(eff.var, raw)?;
                writes.push((eff.slot, eff.var, v));
            }
            for &(slot, var, v) in &writes {
                if !next.get(slot).identical(&v) {
                    next.set(slot, v);
                    sc.mark_slot(slot);
                    sc.mark_var(var);
                }
            }
            sc.writes = writes;
        }

        let mut rules_evaluated = 0usize;
        let mut rule_slots_evaluated = 0usize;

        // Dense changes: full recomputation avoids trigger-scan overhead.
        let dense = self.adaptive && sc.changed.len() * 4 >= prog.slots.max(1);
        if dense {
            for rule in &prog.rules {
                rules_evaluated += 1;
                let tvar = &prog.vars[rule.target_var];
                match rule.foreach_bind {
                    None => {
                        rule_slots_evaluated += 1;
                        let raw = rule.expr.eval(&next, &mut sc.env)?;
                        let v = prog.coerce_var(rule.target_var, raw)?;
                        let slot = tvar.base;
                        if !next.get(slot).identical(&v) {
                            next.set(slot, v);
                            sc.mark_slot(slot);
                            sc.mark_var(rule.target_var);
                        }
                    }
                    Some(b) => {
                        let b = b as usize;
                        rule_slots_evaluated += rule.n;
                        for obj in 0..rule.n {
                            sc.env[b] = obj;
                            let raw = rule.expr.eval(&next, &mut sc.env)?;
                            let v = prog.coerce_var(rule.target_var, raw)?;
                            let slot = tvar.base + obj;
                            if !next.get(slot).identical(&v) {
                                next.set(slot, v);
                                sc.mark_slot(slot);
                                sc.mark_var(rule.target_var);
                            }
                        }
                    }
                }
            }
        } else {
            for rule in &prog.rules {
                let tvar = &prog.vars[rule.target_var];

                // Incremental integer/count aggregate: maintain the target by
                // applying per-object deltas instead of rescanning all objects.
                if let Some(agg) = &rule.agg {
                    let mut objs = std::mem::take(&mut sc.objs);
                    objs.clear();
                    for &s in &sc.changed {
                        let var = &prog.vars[prog.slot_var[s]];
                        if var.n == agg.n && agg.local_bases.iter().any(|b| *b == var.base) {
                            objs.push(s - var.base);
                        }
                    }
                    objs.sort_unstable();
                    objs.dedup();
                    if !objs.is_empty() {
                        let slot = tvar.base;
                        let old = next.get(slot).as_int()?;
                        let mut delta: i64 = 0;
                        for &obj in &objs {
                            sc.env[agg.bind as usize] = obj;
                            let ov = agg.body.eval(state, &mut sc.env)?;
                            let nv = agg.body.eval(&next, &mut sc.env)?;
                            match agg.kind {
                                AggKind::Sum => {
                                    let o = ov.as_int()?;
                                    let n = nv.as_int()?;
                                    let d = n.checked_sub(o).ok_or_else(|| {
                                        EngineError::Overflow("aggregate delta".into())
                                    })?;
                                    delta = delta.checked_add(d).ok_or_else(|| {
                                        EngineError::Overflow("aggregate delta sum".into())
                                    })?;
                                }
                                AggKind::Count => {
                                    delta += (nv.as_bool()? as i64) - (ov.as_bool()? as i64);
                                }
                                _ => {
                                    return Err(EngineError::Internal(
                                        "unsupported aggregate in fast path".into(),
                                    ))
                                }
                            }
                        }
                        let new_val = old.checked_add(delta).ok_or_else(|| {
                            EngineError::Overflow("aggregate target".into())
                        })?;
                        let v = prog.coerce_var(rule.target_var, Value::Int(new_val))?;
                        if !next.get(slot).identical(&v) {
                            next.set(slot, v);
                            sc.mark_slot(slot);
                            sc.mark_var(rule.target_var);
                        }
                        rules_evaluated += 1;
                        rule_slots_evaluated += objs.len() * 2;
                    }
                    sc.objs = objs;
                    continue;
                }

                match rule.foreach_bind {
                    None => {
                        if !triggered(rule, None, sc) {
                            continue;
                        }
                        rules_evaluated += 1;
                        rule_slots_evaluated += 1;
                        let raw = rule.expr.eval(&next, &mut sc.env)?;
                        let v = prog.coerce_var(rule.target_var, raw)?;
                        let slot = tvar.base;
                        if !next.get(slot).identical(&v) {
                            next.set(slot, v);
                            sc.mark_slot(slot);
                            sc.mark_var(rule.target_var);
                        }
                    }
                    Some(b) => {
                        let b = b as usize;
                        // When no whole-variable or fixed input changed, even mixed
                        // rules can only be affected at changed bound indices.
                        if self.direct && !triggered(rule, None, sc) {
                            let mut objs = std::mem::take(&mut sc.objs);
                            objs.clear();
                            for &s in &sc.changed {
                                let var = &prog.vars[prog.slot_var[s]];
                                if rule.dep_bound.iter().any(|(base, _, _)| *base == var.base) {
                                    objs.push(s - var.base);
                                }
                            }
                            objs.sort_unstable();
                            objs.dedup();
                            let n_eval = objs.len();
                            for &obj in &objs {
                                sc.env[b] = obj;
                                let raw = rule.expr.eval(&next, &mut sc.env)?;
                                let v = prog.coerce_var(rule.target_var, raw)?;
                                let slot = tvar.base + obj;
                                if !next.get(slot).identical(&v) {
                                    next.set(slot, v);
                                    sc.mark_slot(slot);
                                    sc.mark_var(rule.target_var);
                                }
                            }
                            sc.objs = objs;
                            if n_eval > 0 {
                                rules_evaluated += 1;
                                rule_slots_evaluated += n_eval;
                            }
                        } else {
                            let mut any = false;
                            for obj in 0..rule.n {
                                if !triggered(rule, Some(obj), sc) {
                                    continue;
                                }
                                any = true;
                                rule_slots_evaluated += 1;
                                sc.env[b] = obj;
                                let raw = rule.expr.eval(&next, &mut sc.env)?;
                                let v = prog.coerce_var(rule.target_var, raw)?;
                                let slot = tvar.base + obj;
                                if !next.get(slot).identical(&v) {
                                    next.set(slot, v);
                                    sc.mark_slot(slot);
                                    sc.mark_var(rule.target_var);
                                }
                            }
                            if any {
                                rules_evaluated += 1;
                            }
                        }
                    }
                }
            }
        }

        let reward = match &prog.reward {
            Some(e) => e.eval(&next, &mut sc.env)?.as_f64()?,
            None => 0.0,
        };
        let mut terminated = false;
        for t in &prog.terminations {
            if t.expr.eval(&next, &mut sc.env)?.as_bool()? {
                terminated = true;
                break;
            }
        }
        let mut invariants = Vec::with_capacity(prog.invariants.len());
        for (i, inv) in prog.invariants.iter().enumerate() {
            let ok = match scopes {
                Some(index) => index[i].check(prog, &inv.expr, &next, sc)?,
                None => inv.expr.eval(&next, &mut sc.env)?.as_bool()?,
            };
            invariants.push((inv.name.clone(), ok));
        }

        Ok(StateStep {
            next,
            reward,
            terminated,
            invariants,
            changed_slots: sc.changed.len(),
            rules_evaluated,
            rule_slots_evaluated,
        })
    }
}
