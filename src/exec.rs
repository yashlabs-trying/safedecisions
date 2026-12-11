use crate::compile::{Action, Program};
use crate::state::State;
use crate::value::Value;
use crate::{EngineError, Result};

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
        for r in &a.requires {
            if !self.prog.eval_bool_read(&r.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("permission requirement {} is not satisfied", r.name),
                });
            }
        }
        for p in &a.pre {
            if !self.prog.eval_bool_read(&p.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("precondition {} is not satisfied", p.name),
                });
            }
        }
        Ok(())
    }

    pub fn available_actions(&self, state: &[Value]) -> Result<Vec<usize>> {
        let mut out = Vec::new();
        for a in &self.prog.actions {
            match self.check_action(state, a) {
                Ok(()) => out.push(a.id),
                Err(EngineError::ActionRejected { .. }) => {}
                Err(e) => return Err(e),
            }
        }
        Ok(out)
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

/// Incremental executor: effects mark slots dirty, then only rules whose
/// dependency slots/variables were dirtied are evaluated, in topological order.
/// A rule's output only dirties consumers when its value actually changes.
pub struct IncrementalExecutor<'a> {
    pub prog: &'a Program,
}

impl<'a> IncrementalExecutor<'a> {
    pub fn new(prog: &'a Program) -> Self {
        IncrementalExecutor { prog }
    }

    pub fn initial_state(&self) -> Result<State> {
        Ok(State::from_values(&self.prog.initial_state()?))
    }

    pub fn check_action(&self, state: &State, a: &Action) -> Result<()> {
        for r in &a.requires {
            if !self.prog.eval_bool_read(&r.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("permission requirement {} is not satisfied", r.name),
                });
            }
        }
        for p in &a.pre {
            if !self.prog.eval_bool_read(&p.expr, state)? {
                return Err(EngineError::ActionRejected {
                    which: a.label.clone(),
                    reason: format!("precondition {} is not satisfied", p.name),
                });
            }
        }
        Ok(())
    }

    pub fn available_actions(&self, state: &State) -> Result<Vec<usize>> {
        let mut out = Vec::new();
        for a in &self.prog.actions {
            match self.check_action(state, a) {
                Ok(()) => out.push(a.id),
                Err(EngineError::ActionRejected { .. }) => {}
                Err(e) => return Err(e),
            }
        }
        Ok(out)
    }

    pub fn step(&self, state: &State, a: &Action) -> Result<StateStep> {
        self.check_action(state, a)?;
        let prog = self.prog;
        let mut next = state.fork();
        let mut env = vec![0usize; prog.num_binds];
        let mut dirty_slot = vec![false; prog.slots];
        let mut dirty_var = vec![false; prog.vars.len()];

        let mut writes: Vec<(usize, usize, Value)> = Vec::with_capacity(a.effects.len());
        for eff in &a.effects {
            let raw = eff.expr.eval(state, &mut env)?;
            let v = prog.coerce_var(eff.var, raw)?;
            writes.push((eff.slot, eff.var, v));
        }
        for (slot, var, v) in writes {
            if !next.get(slot).identical(&v) {
                next.set(slot, v);
                dirty_slot[slot] = true;
                dirty_var[var] = true;
            }
        }

        let mut rules_evaluated = 0usize;
        let mut rule_slots_evaluated = 0usize;
        for rule in &prog.rules {
            let tvar = &prog.vars[rule.target_var];
            match rule.foreach_bind {
                None => {
                    if !rule_triggered(rule, None, &dirty_slot, &dirty_var) {
                        continue;
                    }
                    rules_evaluated += 1;
                    rule_slots_evaluated += 1;
                    let raw = rule.expr.eval(&next, &mut env)?;
                    let v = prog.coerce_var(rule.target_var, raw)?;
                    let slot = tvar.base;
                    if !next.get(slot).identical(&v) {
                        next.set(slot, v);
                        dirty_slot[slot] = true;
                        dirty_var[rule.target_var] = true;
                    }
                }
                Some(b) => {
                    let b = b as usize;
                    let mut any = false;
                    for obj in 0..rule.n {
                        if !rule_triggered(rule, Some(obj), &dirty_slot, &dirty_var) {
                            continue;
                        }
                        any = true;
                        rule_slots_evaluated += 1;
                        env[b] = obj;
                        let raw = rule.expr.eval(&next, &mut env)?;
                        let v = prog.coerce_var(rule.target_var, raw)?;
                        let slot = tvar.base + obj;
                        if !next.get(slot).identical(&v) {
                            next.set(slot, v);
                            dirty_slot[slot] = true;
                            dirty_var[rule.target_var] = true;
                        }
                    }
                    if any {
                        rules_evaluated += 1;
                    }
                }
            }
        }

        let reward = match &prog.reward {
            Some(e) => prog.eval_num_read(e, &next)?,
            None => 0.0,
        };
        let mut terminated = false;
        for t in &prog.terminations {
            if prog.eval_bool_read(&t.expr, &next)? {
                terminated = true;
                break;
            }
        }
        let mut invariants = Vec::with_capacity(prog.invariants.len());
        for inv in &prog.invariants {
            let ok = prog.eval_bool_read(&inv.expr, &next)?;
            invariants.push((inv.name.clone(), ok));
        }

        Ok(StateStep {
            next,
            reward,
            terminated,
            invariants,
            changed_slots: dirty_slot.iter().filter(|x| **x).count(),
            rules_evaluated,
            rule_slots_evaluated,
        })
    }
}

fn rule_triggered(
    rule: &crate::compile::Rule,
    obj: Option<usize>,
    dirty_slot: &[bool],
    dirty_var: &[bool],
) -> bool {
    if rule.dep_vars.iter().any(|v| dirty_var[*v]) {
        return true;
    }
    if rule.dep_slots.iter().any(|s| dirty_slot[*s]) {
        return true;
    }
    if let Some(i) = obj {
        for (base, _bind, _n) in &rule.dep_bound {
            if dirty_slot[*base + i] {
                return true;
            }
        }
    }
    false
}
