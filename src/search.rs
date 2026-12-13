//! Lookahead planning over the incremental executor.
//!
//! Every planner operates on typed, grounded actions only; it never invents
//! action parameters outside the declared finite domains. All planners are
//! single-threaded and deterministic for a given seed.

use crate::compile::Program;
use crate::exec::IncrementalExecutor;
use crate::expr::CExpr;
use crate::state::State;
use crate::value::Value;
use crate::{EngineError, Result};
use std::cmp::Ordering;
use std::collections::{BTreeMap, BinaryHeap, HashMap, VecDeque};
use std::time::Instant;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SearchAlgorithm {
    Bfs,
    Ucs,
    Astar,
    Beam,
    Mcts,
    Assign,
}

impl SearchAlgorithm {
    pub fn parse(s: &str) -> Option<SearchAlgorithm> {
        match s.to_ascii_lowercase().as_str() {
            "bfs" => Some(SearchAlgorithm::Bfs),
            "ucs" | "dijkstra" => Some(SearchAlgorithm::Ucs),
            "astar" | "a*" => Some(SearchAlgorithm::Astar),
            "beam" => Some(SearchAlgorithm::Beam),
            "mcts" => Some(SearchAlgorithm::Mcts),
            "assign" => Some(SearchAlgorithm::Assign),
            _ => None,
        }
    }
}

#[derive(Clone, Debug)]
pub struct SearchConfig {
    pub algorithm: SearchAlgorithm,
    pub horizon: usize,
    pub max_expansions: usize,
    pub beam_width: usize,
    pub seed: u64,
    /// Goal expression; falls back to the domain's `goal` when None.
    pub goal: Option<String>,
    /// When true, successors that violate an invariant are never expanded.
    pub avoid_unsafe: bool,
}

impl Default for SearchConfig {
    fn default() -> Self {
        SearchConfig {
            algorithm: SearchAlgorithm::Bfs,
            horizon: 10,
            max_expansions: 100_000,
            beam_width: 32,
            seed: 1,
            goal: None,
            avoid_unsafe: true,
        }
    }
}

#[derive(Clone, Debug)]
pub struct PlanResult {
    pub found: bool,
    pub algorithm: SearchAlgorithm,
    pub actions: Vec<usize>,
    pub labels: Vec<String>,
    pub rewards: Vec<f64>,
    pub total_reward: f64,
    pub depth: usize,
    pub expanded: usize,
    pub generated: usize,
    pub candidate_actions: Option<usize>,
    pub unique_states: usize,
    pub unsafe_successors: usize,
    pub step_errors: usize,
    pub complete: bool,
    pub termination: String,
    pub final_state: Option<BTreeMap<String, Value>>,
    pub elapsed_ms: f64,
}

impl PlanResult {
    fn candidate(&mut self) -> Result<()> {
        if self.generated >= 2_000_000 {
            return Err(EngineError::Unsupported("resource limit: candidates".into()));
        }
        self.generated += 1;
        Ok(())
    }

    pub(crate) fn empty(algo: SearchAlgorithm, termination: &str, t0: Instant) -> PlanResult {
        PlanResult {
            found: false,
            algorithm: algo,
            actions: Vec::new(),
            labels: Vec::new(),
            rewards: Vec::new(),
            total_reward: 0.0,
            depth: 0,
            expanded: 0,
            generated: 0,
            candidate_actions: None,
            unique_states: 0,
            unsafe_successors: 0,
            step_errors: 0,
            complete: false,
            termination: termination.to_string(),
            final_state: None,
            elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
        }
    }
}

fn goal_expr(prog: &Program, cfg: &SearchConfig) -> Result<CExpr> {
    match &cfg.goal {
        Some(s) => {
            let (e, t) = prog.compile_expr_str(s)?;
            if t != crate::expr::Ty::Bool {
                return Err(EngineError::Type("goal must be a bool expression".into()));
            }
            Ok(e)
        }
        None => prog
            .goal
            .clone()
            .ok_or_else(|| EngineError::Unsupported("no goal expression supplied".into())),
    }
}

fn is_goal(prog: &Program, goal: &CExpr, s: &State) -> Result<bool> {
    prog.eval_bool_read(goal, s)
}

fn invariants_hold(outcome: &crate::exec::StateStep) -> bool {
    outcome.invariants.iter().all(|(_, ok)| *ok)
}

fn labels(prog: &Program, actions: &[usize]) -> Vec<String> {
    actions
        .iter()
        .map(|id| prog.actions.get(*id).map(|a| a.label.clone()).unwrap_or_default())
        .collect()
}

struct Visited {
    map: HashMap<u64, Vec<State>>,
    count: usize,
}

impl Visited {
    fn new() -> Self {
        Visited {
            map: HashMap::new(),
            count: 0,
        }
    }
    /// Returns true if the state is new and was inserted.
    fn insert(&mut self, s: &State) -> bool {
        let bucket = self.map.entry(s.hash()).or_default();
        if bucket.iter().any(|x| x.same(s)) {
            return false;
        }
        bucket.push(s.fork());
        self.count += 1;
        true
    }
}

pub fn plan(prog: &Program, start: &State, cfg: &SearchConfig) -> Result<PlanResult> {
    if cfg.horizon > 10_000 || cfg.max_expansions > 1_000_000 || cfg.beam_width > 100_000 {
        return Err(EngineError::Unsupported("resource limit: search".into()));
    }
    let goal = goal_expr(prog, cfg)?;
    if is_goal(prog, &goal, start)? {
        let mut res = PlanResult::empty(cfg.algorithm, "goal_initial", Instant::now());
        res.found = true;
        res.complete = true;
        res.final_state = Some(prog.state_to_map(&start.to_vec()));
        return Ok(res);
    }
    match cfg.algorithm {
        SearchAlgorithm::Bfs => bfs(prog, start, cfg, &goal),
        SearchAlgorithm::Ucs | SearchAlgorithm::Astar => best_first(prog, start, cfg, &goal),
        SearchAlgorithm::Beam => beam(prog, start, cfg, &goal),
        SearchAlgorithm::Mcts => mcts(prog, start, cfg, &goal),
        SearchAlgorithm::Assign => Err(EngineError::Unsupported(
            "assign requires spec-aware dispatch".into(),
        )),
    }
}

// ---------------------------------- BFS -------------------------------------

fn bfs(prog: &Program, start: &State, cfg: &SearchConfig, goal: &CExpr) -> Result<PlanResult> {
    let t0 = Instant::now();
    let exec = IncrementalExecutor::new(prog);
    let mut res = PlanResult::empty(SearchAlgorithm::Bfs, "budget", t0);
    let mut visited = Visited::new();
    visited.insert(start);
    res.unique_states = visited.count;
    let mut queue: VecDeque<(State, Vec<usize>, Vec<f64>, f64)> = VecDeque::new();
    queue.push_back((start.fork(), Vec::new(), Vec::new(), 0.0));
    let mut exhausted = true;
    while let Some((state, path, rewards, total)) = queue.pop_front() {
        if path.len() >= cfg.horizon {
            continue;
        }
        if res.expanded >= cfg.max_expansions {
            exhausted = false;
            res.termination = "budget".into();
            break;
        }
        res.expanded += 1;
        let acts = exec.available_actions(&state)?;
        for aid in acts {
            let action = prog.find_action(aid)?;
            res.candidate()?;
            let outcome = match exec.step(&state, action) {
                Ok(o) => o,
                Err(_) => {
                    res.step_errors += 1;
                    continue;
                }
            };
            if cfg.avoid_unsafe && !invariants_hold(&outcome) {
                res.unsafe_successors += 1;
                continue;
            }
            if !visited.insert(&outcome.next) {
                continue;
            }
            res.unique_states = visited.count;
            let mut np = path.clone();
            np.push(aid);
            let mut nr = rewards.clone();
            nr.push(outcome.reward);
            let ntotal = total + outcome.reward;
            if is_goal(prog, goal, &outcome.next)? {
                res.found = true;
                res.complete = true;
                res.termination = "goal".into();
                res.actions = np;
                res.labels = labels(prog, &res.actions);
                res.rewards = nr;
                res.total_reward = ntotal;
                res.depth = res.actions.len();
                res.final_state = Some(prog.state_to_map(&outcome.next.to_vec()));
                res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
                return Ok(res);
            }
            if !outcome.terminated {
                queue.push_back((outcome.next, np, nr, ntotal));
            }
        }
    }
    res.complete = exhausted && res.step_errors == 0;
    if exhausted && res.step_errors != 0 {
        res.termination = "evaluation_error".into();
    } else if exhausted {
        res.termination = "frontier_exhausted".into();
    }
    res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(res)
}

// ------------------------------ UCS / A* ------------------------------------

#[derive(Debug)]
struct HeapItem {
    f: f64,
    seq: u64,
    node: usize,
}

impl PartialEq for HeapItem {
    fn eq(&self, other: &Self) -> bool {
        self.f.to_bits() == other.f.to_bits() && self.seq == other.seq
    }
}
impl Eq for HeapItem {}
impl Ord for HeapItem {
    fn cmp(&self, other: &Self) -> Ordering {
        // reversed for a min-heap on f, tie-break on insertion order
        other
            .f
            .total_cmp(&self.f)
            .then_with(|| other.seq.cmp(&self.seq))
    }
}
impl PartialOrd for HeapItem {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

struct PathNode {
    terminal: bool,
    state: State,
    parent: Option<usize>,
    action: Option<usize>,
    reward: f64,
    g: f64,
    depth: usize,
}

// Projection for total Boolean transitions only. Every writer of a
// relevant slot is retained, including its prerequisites and permissions.
// Dropping any other step preserves this projection, never increases cost
// or depth, and cannot hide an evaluation error in this restricted fragment.
fn relevant<'a>(p: &'a Program, goal: &CExpr) -> Option<Vec<&'a crate::Action>> {
    use crate::expr::{BinOp, Ty, UnOp};
    if p.unmodeled || !p.rules.is_empty() || !p.terminations.is_empty()
        || !p.invariants.is_empty() || p.reward.is_some()
        || p.vars.iter().any(|v| v.ty!=Ty::Bool || v.min.is_some() || v.max.is_some()) {
        return None;
    }
    fn reads(e: &CExpr, slots: &mut Vec<usize>) -> Option<()> {
        match e {
            CExpr::Slot(i) => slots.push(*i),
            CExpr::Const(Value::Bool(_)) => (),
            CExpr::Unary(UnOp::Not,x) => reads(x,slots)?,
            CExpr::Binary(BinOp::And|BinOp::Or,x,y) => { reads(x,slots)?; reads(y,slots)?; }
            _ => return None,
        }
        Some(())
    }
    let mut pending=Vec::new();
    reads(goal,&mut pending)?;
    let mut writers=HashMap::<usize,Vec<usize>>::new();
    let mut inputs=vec![Vec::new();p.actions.len()];
    for a in &p.actions {
        if a.cost>1e9 {return None;}
        for e in &a.effects {
            if !matches!(e.expr,CExpr::Const(Value::Bool(_))) {return None;}
            writers.entry(e.slot).or_default().push(a.id);
        }
        for guard in a.requires.iter().chain(&a.pre) {
            reads(&guard.expr,&mut inputs[a.id])?;
        }
    }
    let mut keep=vec![false;p.actions.len()];
    while let Some(slot)=pending.pop() {
        if let Some(ids)=writers.remove(&slot) {
            for id in ids {
                keep[id]=true;
                pending.append(&mut inputs[id]);
            }
        }
    }
    Some(p.actions.iter().filter(|a|keep[a.id]).collect())
}

fn best_first(
    prog: &Program,
    start: &State,
    cfg: &SearchConfig,
    goal: &CExpr,
) -> Result<PlanResult> {
    let t0 = Instant::now();
    let exec = IncrementalExecutor::new(prog);
    let astar = cfg.algorithm == SearchAlgorithm::Astar;
    let mut res = PlanResult::empty(cfg.algorithm, "budget", t0);

    let candidates = if astar { None } else { relevant(prog,goal) };
    res.candidate_actions = candidates.as_ref().map(Vec::len);
    let mut h0 = 0.0;
    if astar {
        if let Some(h) = &prog.heuristic {
            h0 = prog.eval_num_read(h, start)?;
        }
    }
    let mut nodes: Vec<PathNode> = vec![PathNode {
        terminal: false,
        state: start.fork(),
        parent: None,
        action: None,
        reward: 0.0,
        g: 0.0,
        depth: 0,
    }];
    let mut heap: BinaryHeap<HeapItem> = BinaryHeap::new();
    heap.push(HeapItem {
        f: h0,
        seq: 0,
        node: 0,
    });
    let mut seq = 1u64;
    // A cheaper arrival can use more steps and leave too little horizon.
    // Compare both cost and depth, retaining indices into the existing arena.
    let mut arrivals: HashMap<u64, Vec<usize>> = HashMap::new();
    arrivals.insert(start.hash(), vec![0]);
    let mut exhausted = true;

    while let Some(item) = heap.pop() {
        let node_idx = item.node;
        let n = &nodes[node_idx];
        let (state, g, depth) = (n.state.fork(), n.g, n.depth);
        if is_goal(prog, goal, &state)? {
            // reconstruct
            let mut acts = Vec::new();
            let mut rews = Vec::new();
            let mut cur = Some(node_idx);
            while let Some(i) = cur {
                let n = &nodes[i];
                if let Some(a) = n.action {
                    acts.push(a);
                    rews.push(n.reward);
                }
                cur = n.parent;
            }
            acts.reverse();
            rews.reverse();
            res.found = true;
            res.complete = true;
            res.termination = "goal".into();
            res.actions = acts;
            res.labels = labels(prog, &res.actions);
            res.rewards = rews;
            res.total_reward = res.rewards.iter().sum();
            res.unique_states = arrivals.len();
            res.depth = res.actions.len();
            res.final_state = Some(prog.state_to_map(&state.to_vec()));
            res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
            return Ok(res);
        }
        if depth >= cfg.horizon || n.terminal {
            continue;
        }
        if res.expanded >= cfg.max_expansions {
            exhausted = false;
            break;
        }
        res.expanded += 1;
        let acts = match &candidates {
            Some(actions) => prog.available_from(&state, actions.iter().copied())?,
            None => exec.available_actions(&state)?,
        };
        for aid in acts {
            let action = prog.find_action(aid)?;
            res.candidate()?;
            let outcome = match exec.step(&state, action) {
                Ok(o) => o,
                Err(_) => {
                    res.step_errors += 1;
                    continue;
                }
            };
            if cfg.avoid_unsafe && !invariants_hold(&outcome) {
                res.unsafe_successors += 1;
                continue;
            }
            let ng = g + action.cost;
            if !ng.is_finite() {
                return Err(EngineError::Overflow("path cost".into()));
            }
            let bucket = arrivals.entry(outcome.next.hash()).or_default();
            if bucket.iter().any(|&id| {
                let prev = &nodes[id];
                prev.g <= ng && prev.depth <= depth + 1 && prev.state.same(&outcome.next)
            }) {
                continue;
            }
            bucket.push(nodes.len());
            let mut h = 0.0;
            if astar {
                if let Some(he) = &prog.heuristic {
                    h = prog.eval_num_read(he, &outcome.next)?;
                }
            }
            let idx = nodes.len();
            nodes.push(PathNode {
                terminal: outcome.terminated,
                state: outcome.next,
                parent: Some(node_idx),
                action: Some(aid),
                reward: outcome.reward,
                g: ng,
                depth: depth + 1,
            });
            heap.push(HeapItem {
                f: ng + h,
                seq,
                node: idx,
            });
            seq += 1;
        }
    }
    res.complete = exhausted && res.step_errors == 0;
    res.termination = if exhausted && res.step_errors != 0 {
        "evaluation_error".into()
    } else if exhausted {
        "frontier_exhausted".into()
    } else {
        "budget".into()
    };
    res.unique_states = arrivals.len();
    res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(res)
}

// ---------------------------------- Beam ------------------------------------

fn beam(prog: &Program, start: &State, cfg: &SearchConfig, goal: &CExpr) -> Result<PlanResult> {
    let t0 = Instant::now();
    let exec = IncrementalExecutor::new(prog);
    let mut res = PlanResult::empty(SearchAlgorithm::Beam, "horizon", t0);
    let mut beam: Vec<(State, Vec<usize>, Vec<f64>, f64)> =
        vec![(start.fork(), Vec::new(), Vec::new(), 0.0)];
    let mut visited = Visited::new();
    visited.insert(start);
    for depth in 0..cfg.horizon {
        let mut candidates: Vec<(State, Vec<usize>, Vec<f64>, f64, f64)> = Vec::new();
        for (state, path, rewards, total) in &beam {
            if depth >= cfg.horizon {
                continue;
            }
            if res.expanded >= cfg.max_expansions {
                res.termination = "budget".into();
                res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
                return Ok(res);
            }
            res.expanded += 1;
            let acts = exec.available_actions(state)?;
            for aid in acts {
                let action = prog.find_action(aid)?;
                res.candidate()?;
                let outcome = match exec.step(state, action) {
                    Ok(o) => o,
                    Err(_) => {
                        res.step_errors += 1;
                        continue;
                    }
                };
                if cfg.avoid_unsafe && !invariants_hold(&outcome) {
                    res.unsafe_successors += 1;
                    continue;
                }
                if is_goal(prog, goal, &outcome.next)? {
                    let mut np = path.clone();
                    np.push(aid);
                    let mut nr = rewards.clone();
                    nr.push(outcome.reward);
                    res.found = true;
                    res.termination = "goal".into();
                    res.actions = np;
                    res.labels = labels(prog, &res.actions);
                    res.rewards = nr;
                    res.total_reward = total + outcome.reward;
                    res.depth = res.actions.len();
                    res.unique_states = visited.count;
                    res.final_state = Some(prog.state_to_map(&outcome.next.to_vec()));
                    res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
                    return Ok(res);
                }
                if outcome.terminated || !visited.insert(&outcome.next) {
                    continue;
                }
                let mut np = path.clone();
                np.push(aid);
                let mut nr = rewards.clone();
                nr.push(outcome.reward);
                let ntotal = total + outcome.reward;
                let h = match &prog.heuristic {
                    Some(he) => prog.eval_num_read(he, &outcome.next)?,
                    None => 0.0,
                };
                candidates.push((outcome.next, np, nr, ntotal, ntotal + h));
            }
        }
        if candidates.is_empty() {
            res.termination = "beam_exhausted".into();
            break;
        }
        candidates.sort_by(|a, b| b.4.total_cmp(&a.4));
        candidates.truncate(cfg.beam_width.max(1));
        beam = candidates
            .into_iter()
            .map(|(s, p, r, t, _)| (s, p, r, t))
            .collect();
        res.unique_states = visited.count;
    }
    res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(res)
}

// ---------------------------------- MCTS ------------------------------------

struct MNode {
    terminal: bool,
    state: State,
    parent: Option<usize>,
    action: Option<usize>,
    reward: f64,
    depth: usize,
    children: Vec<usize>,
    untried: Vec<usize>,
    visits: u64,
    value: f64,
}

struct Rng(u64);
impl Rng {
    fn new(seed: u64) -> Self {
        Rng(seed.max(1))
    }
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }
    fn below(&mut self, n: usize) -> usize {
        if n == 0 {
            0
        } else {
            (self.next() % n as u64) as usize
        }
    }
}

fn mcts(prog: &Program, start: &State, cfg: &SearchConfig, goal: &CExpr) -> Result<PlanResult> {
    let t0 = Instant::now();
    let exec = IncrementalExecutor::new(prog);
    let mut res = PlanResult::empty(SearchAlgorithm::Mcts, "budget", t0);
    let mut rng = Rng::new(cfg.seed);
    let root_actions = exec.available_actions(start)?;
    let mut tree: Vec<MNode> = vec![MNode {
        terminal: false,
        state: start.fork(),
        parent: None,
        action: None,
        reward: 0.0,
        depth: 0,
        children: Vec::new(),
        untried: root_actions,
        visits: 0,
        value: 0.0,
    }];
    let c = std::f64::consts::SQRT_2;

    for _ in 0..cfg.max_expansions {
        // --- selection
        let mut cur = 0usize;
        while tree[cur].untried.is_empty() && !tree[cur].children.is_empty() {
            let mut best = tree[cur].children[0];
            let mut best_score = f64::NEG_INFINITY;
            for &ch in &tree[cur].children {
                let n = &tree[ch];
                if n.visits == 0 {
                    best = ch;
                    break;
                }
                let exploit = n.value / n.visits as f64;
                let explore = c * ((tree[cur].visits.max(1) as f64).ln() / n.visits as f64).sqrt();
                let score = exploit + explore;
                if score > best_score {
                    best_score = score;
                    best = ch;
                }
            }
            cur = best;
        }
        if tree[cur].depth >= cfg.horizon {
            // backprop leaf value as-is
            let v = 0.0;
            backprop(&mut tree, cur, v);
            continue;
        }
        // --- expansion
        let node_idx = if tree[cur].untried.is_empty() {
            cur
        } else {
            let k = rng.below(tree[cur].untried.len());
            let aid = tree[cur].untried.swap_remove(k);
            let action = prog.find_action(aid)?;
            res.candidate()?;
            match exec.step(&tree[cur].state, action) {
                Ok(out) => {
                    if cfg.avoid_unsafe && !invariants_hold(&out) {
                        res.unsafe_successors += 1;
                        cur
                    } else {
                        let child = tree.len();
                        let depth = tree[cur].depth + 1;
                        let untried = if out.terminated {
                            Vec::new()
                        } else {
                            exec.available_actions(&out.next)?
                        };
                        tree.push(MNode {
                            terminal: out.terminated,
                            state: out.next,
                            parent: Some(cur),
                            action: Some(aid),
                            reward: out.reward,
                            depth,
                            children: Vec::new(),
                            untried,
                            visits: 0,
                            value: 0.0,
                        });
                        tree[cur].children.push(child);
                        child
                    }
                }
                Err(_) => {
                    res.step_errors += 1;
                    cur
                }
            }
        };
        res.expanded += 1;
        // --- simulation
        let (mut sim_state, mut sim_depth, mut total) = {
            let n = &tree[node_idx];
            (n.state.fork(), n.depth, 0.0)
        };
        let mut reached = is_goal(prog, goal, &sim_state)?;
        let mut rollout = Vec::new();
        let mut terminal = tree[node_idx].terminal;
        while !reached && !terminal && sim_depth < cfg.horizon {
            let acts = exec.available_actions(&sim_state)?;
            if acts.is_empty() {
                break;
            }
            let aid = acts[rng.below(acts.len())];
            let action = prog.find_action(aid)?;
            res.candidate()?;
            match exec.step(&sim_state, action) {
                Ok(out) => {
                    if cfg.avoid_unsafe && !invariants_hold(&out) {
                        break;
                    }
                    total += out.reward;
                    terminal = out.terminated;
                    rollout.push((aid, out.reward));
                    sim_state = out.next;
                    sim_depth += 1;
                    reached = is_goal(prog, goal, &sim_state)?;
                }
                Err(_) => break,
            }
        }
        if !reached {
            backprop(&mut tree, node_idx, total);
            continue;
        }
        // A goal reached during simulation needs both the tree path and rollout.
        let mut cur = Some(node_idx);
        while let Some(i) = cur {
            let n = &tree[i];
            if let Some(a) = n.action {
                res.actions.push(a);
                res.rewards.push(n.reward);
            }
            cur = n.parent;
        }
        res.actions.reverse();
        res.rewards.reverse();
        for (id, reward) in rollout {
            res.actions.push(id);
            res.rewards.push(reward);
        }
        res.found = true;
        res.labels = labels(prog, &res.actions);
        res.total_reward = res.rewards.iter().sum();
        res.depth = res.actions.len();
        res.termination = "goal".into();
        res.final_state = Some(prog.state_to_map(&sim_state.to_vec()));
        break;
    }
    res.unique_states = tree.len();
    res.elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(res)
}

fn backprop(tree: &mut [MNode], mut idx: usize, value: f64) {
    loop {
        tree[idx].visits += 1;
        tree[idx].value += value;
        match tree[idx].parent {
            Some(p) => idx = p,
            None => break,
        }
    }
}
