//! In-process simulation only. Every branch borrows the same immutable program,
//! executor scratch and finite work budget. No global cache or transferable states.
use crate::{verify, EngineError, IncrementalExecutor, Program, Result, State, Verdict};
use serde::Serialize;
use std::{
    cell::{Cell, RefCell},
    rc::Rc,
    sync::atomic::{AtomicBool, Ordering},
    time::Instant,
};

struct Context<'a> {
    replay: RefCell<Option<Replay>>,
    scopes: Vec<crate::exec::Scope>,
    exec: IncrementalExecutor<'a>,
    initial: State,
    remaining: Cell<usize>,
    deadline: Instant,
    cancel: &'a AtomicBool,
}

pub struct Session<'a> {
    ctx: Rc<Context<'a>>,
    current: State,
    terminal: bool,
}

#[derive(Default)]
struct Replay {
    last: Option<(State, State, Prediction)>,
    hits: usize,
    misses: usize,
}

#[derive(Clone, Serialize, Debug)]
pub struct Prediction {
    pub schema: u32,
    pub model: String,
    pub compiler: &'static str,
    pub action: usize,
    pub before: u64,
    pub after: u64,
    pub changes: usize,
    pub reward: f64,
    pub cost: f64,
    pub terminated: bool,
    pub goal: Option<bool>,
    pub invariants: Vec<(String, bool)>,
    pub scope: &'static str,
}

impl<'a> Session<'a> {
    pub fn new(
        p: &'a Program,
        units: usize,
        deadline: Instant,
        cancel: &'a AtomicBool,
    ) -> Result<Self> {
        if p.unmodeled || p.has_unmodeled_action {
            return Err(EngineError::Unsupported("incomplete model".into()));
        }
        let exec = IncrementalExecutor::new(p);
        let initial = exec.initial_state()?;
        if verify::check_plan(p, &initial, &[])?.kind != verify::VerdictKind::Safe {
            return Err(EngineError::InvariantViolation {
                name: "initial".into(),
            });
        }
        let current = initial.fork();
        let ctx = Rc::new(Context {
            replay: RefCell::new(None),
            scopes: p.invariants.iter().map(|inv| crate::exec::Scope::new(p, &inv.expr)).collect(),
            exec,
            initial,
            remaining: Cell::new(units.min(10_000_000)),
            deadline,
            cancel,
        });
        let s = Self {
            ctx,
            current,
            terminal: false,
        };
        s.charge(0)?;
        Ok(s)
    }

    fn charge(&self, n: usize) -> Result<()> {
        if self.ctx.cancel.load(Ordering::Relaxed) {
            return Err(EngineError::Budget("CANCELLED".into()));
        }
        if Instant::now() >= self.ctx.deadline {
            return Err(EngineError::Budget("TIMEOUT".into()));
        }
        let left = self
            .ctx
            .remaining
            .get()
            .checked_sub(n)
            .ok_or_else(|| EngineError::Budget("RESOURCE_EXHAUSTED".into()))?;
        self.ctx.remaining.set(left);
        Ok(())
    }

    pub fn observe(&self) -> &State {
        &self.current
    }

    /// Opt into one deterministic transition shared across this session's forks.
    /// Changing the setting clears the entry and counters for every sibling.
    pub fn set_replay_cache(&mut self, enabled: bool) {
        *self.ctx.replay.borrow_mut() = enabled.then(Replay::default);
    }

    /// Successful reuses and lookup misses since the last configuration change.
    pub fn replay_counts(&self) -> Option<(usize, usize)> {
        self.ctx.replay.borrow().as_ref().map(|r| (r.hits, r.misses))
    }

    pub fn reset(&mut self) -> Result<()> {
        self.charge(1)?;
        self.current = self.ctx.initial.fork();
        self.terminal = false;
        Ok(())
    }

    pub fn fork(&self) -> Result<Self> {
        self.charge(1)?;
        if Rc::strong_count(&self.ctx) >= 256 {
            return Err(EngineError::Budget("RESOURCE_EXHAUSTED".into()));
        }
        Ok(Self {
            ctx: self.ctx.clone(),
            current: self.current.fork(),
            terminal: self.terminal,
        })
    }

    pub fn available(&self) -> Result<Vec<usize>> {
        self.charge(1)?;
        if self.terminal {
            return Ok(vec![]);
        }
        self.ctx.exec.available_actions(&self.current)
    }

    pub fn verify(&self, ids: &[usize]) -> Result<Verdict> {
        if ids.len() > 10000 {
            return Err(EngineError::Budget("RESOURCE_EXHAUSTED".into()));
        }
        if self.terminal && !ids.is_empty() {
            return Err(EngineError::Unsupported("terminal".into()));
        }
        self.charge(1 + ids.len())?;
        let verdict = verify::check_plan(self.ctx.exec.prog, &self.current, ids)?;
        self.charge(0)?;
        Ok(verdict)
    }

    pub fn step(&mut self, id: usize) -> Result<Prediction> {
        if self.terminal {
            return Err(EngineError::Unsupported("terminal".into()));
        }
        self.charge(1)?;
        let p = self.ctx.exec.prog;
        let action = p.find_action(id)?;
        let cache = &self.ctx.replay;
        if let Some(r) = cache.borrow_mut().as_mut() {
            if let Some((before, after, pred)) = &r.last {
                if pred.action == id && before.same(&self.current) {
                    let result = pred.clone();
                    let next = after.fork();
                    self.charge(0)?;
                    r.hits += 1;
                    self.current = next;
                    self.terminal = result.terminated;
                    return Ok(result);
                }
            }
            r.misses += 1;
        }
        let out = self.ctx.exec.from_verified(&self.current, action, &self.ctx.scopes)?;
        if let Some((name, _)) = out.invariants.iter().find(|(_, ok)| !*ok) {
            return Err(EngineError::InvariantViolation { name: name.clone() });
        }
        let goal = p
            .goal
            .as_ref()
            .map(|g| p.eval_bool_read(g, &out.next))
            .transpose()?;
        let evidence = Prediction {
            schema: p.version,
            model: p.name.clone(),
            compiler: env!("CARGO_PKG_VERSION"),
            action: id,
            before: self.current.hash(),
            after: out.next.hash(),
            changes: out.changed_slots,
            cost: action.cost,
            reward: out.reward,
            terminated: out.terminated,
            goal,
            invariants: out.invariants,
            scope: "declared transition only, no optimality or physical guarantee",
        };
        if let Some(r) = cache.borrow_mut().as_mut() {
            let entry = (self.current.fork(), out.next.fork(), evidence.clone());
            self.charge(0)?;
            r.last = Some(entry);
        } else {
            self.charge(0)?;
        }
        self.current = out.next;
        self.terminal = out.terminated;
        Ok(evidence)
    }
}
