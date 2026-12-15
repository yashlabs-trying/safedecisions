use crate::error::{Result, SpatialError};
use crate::expr::{EvalEnv, Expr, Type, Value};
use crate::geom::Vec3;
use crate::model::*;
use crate::units::{to_si, Unit};
use crate::validate::{var_type, world_type_env, require_valid};
use std::collections::{BTreeMap, HashMap};
use std::sync::Arc;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SimState {
    pub time: f64,
    /// Continuous scalar state values in SI canonical units.
    pub scalars: BTreeMap<String, f64>,
    pub discrete: BTreeMap<String, DiscreteValue>,
    /// Controls currently set (in SI units). Unset controls are absent.
    pub controls: BTreeMap<String, f64>,
    /// Translational particle state for core dynamics (world frame, SI).
    pub entity_pos: BTreeMap<String, [f64; 3]>,
    pub entity_vel: BTreeMap<String, [f64; 3]>,
    /// Persistent extra force set by SetForce actions (N, world frame).
    pub entity_extra_force: BTreeMap<String, [f64; 3]>,
    pub rng_state: u64,
}

impl SimState {
    pub fn with_time(&self, time: f64) -> SimState { let mut s = self.clone(); s.time = time; s }
    pub fn entity_position(&self, id: &str) -> Option<Vec3> { self.entity_pos.get(id).map(|p| Vec3::from_array(*p)) }
    pub fn entity_velocity(&self, id: &str) -> Option<Vec3> { self.entity_vel.get(id).map(|v| Vec3::from_array(*v)) }
}

#[derive(Debug, Clone)]
pub struct EventRecord {
    pub time: f64,
    pub mechanism_id: String,
    pub frame_index: Option<usize>,
}

#[derive(Debug, Clone)]
pub struct FrameRecord {
    pub time: f64,
    pub state: SimState,
    pub invariants: BTreeMap<String, f64>,
    pub guard_values: BTreeMap<String, Option<f64>>,
}

#[derive(Debug, Clone)]
pub struct Trajectory {
    pub frames: Vec<FrameRecord>,
    pub events: Vec<EventRecord>,
    pub method: String,
    pub dt: f64,
    pub substeps: usize,
}

#[derive(Debug, Clone)]
struct CompiledEvent {
    id: String,
    priority: i32,
    guard: Expr,
    effects: Vec<CompiledEffect>,
}

#[derive(Debug, Clone)]
enum EffectTarget {
    Scalar(usize),
    Discrete(String, String), // name, dtype
}

#[derive(Debug, Clone)]
struct CompiledEffect { target: EffectTarget, expr: Expr, mode: String }

#[derive(Debug, Clone)]
struct CompiledOde {
    id: String,
    priority: i32,
    /// target scalar index -> expression
    derivatives: Vec<(usize, Expr)>,
    applicability: Option<Expr>,
    params: Vec<(String, Option<f64>, f64, String)>, // name, SI value, scale, unit
}

#[derive(Debug, Clone)]
struct CompiledForce {
    id: String,
    priority: i32,
    target: String,
    expr: Expr,
    applicability: Option<Expr>,
    params: Vec<(String, Option<f64>, f64, String)>,
}

#[derive(Debug, Clone)]
struct CompiledAlgebraic {
    id: String,
    priority: i32,
    equations: Vec<(usize, Expr)>,
    applicability: Option<Expr>,
    params: Vec<(String, Option<f64>, f64, String)>,
}

#[derive(Debug, Clone)]
struct CompiledDiscrete {
    id: String,
    priority: i32,
    equations: Vec<(EffectTarget, Expr)>,
    applicability: Option<Expr>,
    params: Vec<(String, Option<f64>, f64, String)>,
}

#[derive(Debug, Clone)]
struct CompiledInvariant {
    id: String,
    expr: Expr,
    dissipation: Option<Expr>,
    external_power: Option<Expr>,
}

#[derive(Debug, Clone)]
struct DynamicEntity {
    id: String,
    mass: f64,
    pos_start: usize,
    vel_start: usize,
}

/// Compiled, immutable core program shared across branches.
#[derive(Debug, Clone)]
pub struct CoreProgram {
    pub world: Arc<World>,
    scalar_index: HashMap<String, usize>,
    scalar_names: Vec<String>,
    scalar_units: Vec<Unit>,
    entities: Vec<DynamicEntity>,
    entity_index: HashMap<String, usize>,
    k: usize,
    odes: Vec<CompiledOde>,
    forces: Vec<CompiledForce>,
    algebraics: Vec<CompiledAlgebraic>,
    discretes: Vec<CompiledDiscrete>,
    events: Vec<CompiledEvent>,
    invariants: Vec<CompiledInvariant>,
    method: String,
    /// ODE state-var pairs (position index, velocity index, acceleration contributions).
    pairs: HashMap<usize, (usize, Vec<Expr>, String)>,
    unpaired_scalar_vars: Vec<usize>,
}

fn compile_expr(src: &str) -> Result<Expr> { Expr::parse(src) }

fn mech_params(m: &Mechanism) -> Result<Vec<(String, Option<f64>, f64, String)>> {
    let mut out = Vec::new();
    for p in &m.parameters {
        let u = Unit::parse(&p.unit)?;
        out.push((p.name.clone(), p.value, u.scale, p.unit.clone()));
    }
    Ok(out)
}

impl CoreProgram {
    pub fn compile(world: Arc<World>) -> Result<CoreProgram> {
        if world.backend.kind != "internal" {
            return Err(SpatialError::Backend(format!("CoreProgram requires internal backend, got `{}`", world.backend.kind)));
        }
        require_valid(&world)?;
        let method = world.backend.method.clone();
        if !matches!(method.as_str(), "rk4" | "semi_implicit" | "verlet") {
            return Err(SpatialError::Unsupported(format!("core integrator method `{method}` is not supported (use rk4, semi_implicit, or verlet)")));
        }
        let mut scalar_names = Vec::new();
        let mut scalar_units = Vec::new();
        let mut scalar_index = HashMap::new();
        for s in &world.state.scalars {
            scalar_index.insert(s.name.clone(), scalar_names.len());
            scalar_names.push(s.name.clone());
            scalar_units.push(Unit::parse(&s.unit)?);
        }

        // Dynamic entities in the core backend: rigid bodies whose translational state is needed.
        let mut entities = Vec::new();
        let mut entity_index = HashMap::new();
        let mut layout = scalar_names.len();
        let mut entity_dynamic_names: Vec<String> = Vec::new();
        let mut entity_set = std::collections::BTreeSet::new();
        for m in &world.mechanisms {
            if matches!(m.kind, MechanismKind::Force | MechanismKind::Gravity) && m.enabled && !m.backend_owned {
                if let Some(t) = &m.target { entity_set.insert(t.clone()); }
            }
        }
        for a in &world.actions {
            if matches!(a.kind, ActionKind::ApplyImpulse | ActionKind::SetVelocity | ActionKind::SetForce) {
                if let Some(t) = &a.target { entity_set.insert(t.clone()); }
            }
        }
        for e in &world.entities {
            if e.kind == EntityKind::RigidBody {
                let force_related = entity_set.contains(&e.id);
                let has_vel = e.linear_velocity.as_ref().and_then(|v| v.value).is_some();
                if force_related || has_vel {
                    let mass_q = e.mass.as_ref().ok_or_else(|| SpatialError::UnknownState(format!("entity `{}`: mass unknown but core dynamics requested", e.id)))?;
                    let mass_val = mass_q.value.ok_or_else(|| SpatialError::UnknownState(format!("entity `{}`: mass unknown", e.id)))?;
                    let mass = to_si(mass_val, &mass_q.unit)?;
                    if !(mass > 0.0) { return Err(SpatialError::Validation(format!("entity `{}` mass must be > 0", e.id))); }
                    entity_index.insert(e.id.clone(), entities.len());
                    entities.push(DynamicEntity { id: e.id.clone(), mass, pos_start: layout, vel_start: layout + 3 });
                    entity_dynamic_names.push(e.id.clone());
                    layout += 6;
                }
            }
        }
        let k = layout;

        // Compile mechanisms.
        let mut odes = Vec::new();
        let mut forces = Vec::new();
        let mut algebraics = Vec::new();
        let mut discretes = Vec::new();
        let mut events = Vec::new();
        let mut derivative_contributions: HashMap<usize, Vec<(String, Expr)>> = HashMap::new();

        for m in &world.mechanisms {
            if !m.enabled || m.backend_owned { continue; }
            let applicability = match &m.applicability.condition {
                Some(src) => Some(compile_expr(src)?),
                None => None,
            };
            match m.kind {
                MechanismKind::Ode => {
                    let mut derivatives = Vec::new();
                    for (local, src) in &m.derivatives {
                        let global = crate::validate::resolve_binding(m, local);
                        let idx = *scalar_index.get(&global).ok_or_else(|| SpatialError::Validation(format!("mechanism {}: unknown derivative target {}", m.id, global)))?;
                        let expr = compile_expr(src)?;
                        derivative_contributions.entry(idx).or_default().push((m.id.clone(), expr.clone()));
                        derivatives.push((idx, expr));
                    }
                    odes.push(CompiledOde { id: m.id.clone(), priority: m.priority, derivatives, applicability, params: mech_params(m)? });
                }
                MechanismKind::Force | MechanismKind::Gravity => {
                    let target = m.target.clone().ok_or_else(|| SpatialError::Validation(format!("mechanism {}: missing target", m.id)))?;
                    if !entities.iter().any(|e| e.id == target) {
                        return Err(SpatialError::UnknownState(format!("mechanism {} targets `{target}` which is not a dynamic rigid body in the core backend", m.id)));
                    }
                    let expr = compile_expr(m.force.as_ref().ok_or_else(|| SpatialError::Validation(format!("mechanism {}: missing force expression", m.id)))?)?;
                    forces.push(CompiledForce { id: m.id.clone(), priority: m.priority, target, expr, applicability, params: mech_params(m)? });
                }
                MechanismKind::Algebraic => {
                    let mut equations = Vec::new();
                    for (target, src) in &m.equations {
                        let idx = *scalar_index.get(target).ok_or_else(|| SpatialError::Validation(format!("mechanism {}: unknown algebraic target {}", m.id, target)))?;
                        equations.push((idx, compile_expr(src)?));
                    }
                    algebraics.push(CompiledAlgebraic { id: m.id.clone(), priority: m.priority, equations, applicability, params: mech_params(m)? });
                }
                MechanismKind::DiscreteUpdate => {
                    let mut equations = Vec::new();
                    for (target, src) in &m.equations {
                        let tgt = if let Some(idx) = scalar_index.get(target) {
                            EffectTarget::Scalar(*idx)
                        } else if let Some(d) = world.state.discrete.iter().find(|d| &d.name == target) {
                            EffectTarget::Discrete(d.name.clone(), d.dtype.clone())
                        } else {
                            return Err(SpatialError::Validation(format!("mechanism {}: unknown discrete target {}", m.id, target)));
                        };
                        equations.push((tgt, compile_expr(src)?));
                    }
                    discretes.push(CompiledDiscrete { id: m.id.clone(), priority: m.priority, equations, applicability, params: mech_params(m)? });
                }
                MechanismKind::Event => {
                    let guard = compile_expr(m.guard.as_ref().ok_or_else(|| SpatialError::Validation(format!("event {} missing guard", m.id)))?)?;
                    let mut effects = Vec::new();
                    for eff in &m.effects {
                        let tgt = if let Some(idx) = scalar_index.get(&eff.target) {
                            EffectTarget::Scalar(*idx)
                        } else if let Some(d) = world.state.discrete.iter().find(|d| &d.name == &eff.target) {
                            EffectTarget::Discrete(d.name.clone(), d.dtype.clone())
                        } else {
                            return Err(SpatialError::Validation(format!("event {}: unknown effect target {}", m.id, eff.target)));
                        };
                        effects.push(CompiledEffect { target: tgt, expr: compile_expr(&eff.expr)?, mode: eff.mode.clone() });
                    }
                    events.push(CompiledEvent { id: m.id.clone(), priority: m.priority, guard, effects });
                }
            }
        }

        // Identify position/velocity pairs for symplectic methods.
        let mut pairs = HashMap::new();
        let mut used_vel = std::collections::HashSet::new();
        let mut unpaired = Vec::new();
        for idx in 0..scalar_names.len() {
            let contribs = derivative_contributions.get(&idx);
            let mut paired = false;
            if let Some(cs) = contribs {
                if cs.len() == 1 {
                    if let Expr::Var(vname) = &cs[0].1 {
                        if let Some(&vidx) = scalar_index.get(vname) {
                            if vidx != idx && derivative_contributions.contains_key(&vidx) && !used_vel.contains(&vidx) {
                                let acc_exprs: Vec<Expr> = derivative_contributions[&vidx].iter().map(|(_, e)| e.clone()).collect();
                                // Only valid if velocity derivative is not itself a simple variable chain that is another pair target.
                                let vel_deriv_is_pair = matches!(acc_exprs.as_slice(), [Expr::Var(w)] if scalar_index.get(w) == Some(&idx));
                                if !vel_deriv_is_pair || scalar_names.len() <= 2 {
                                    pairs.insert(idx, (vidx, acc_exprs, cs[0].0.clone()));
                                    used_vel.insert(vidx);
                                    paired = true;
                                }
                            }
                        }
                    }
                }
            }
            if !paired { unpaired.push(idx); }
        }
        // Any velocity that is part of a pair is not unpaired.
        let unpaired_scalar_vars: Vec<usize> = unpaired.into_iter().filter(|i| !used_vel.contains(i)).collect();
        if matches!(method.as_str(), "semi_implicit" | "verlet") {
            if !unpaired_scalar_vars.is_empty() {
                return Err(SpatialError::Unsupported(format!(
                    "method `{method}` requires scalar ODE variables to form derivative pairs (x' = v, v' = f); unpaired variables: {:?}",
                    unpaired_scalar_vars.iter().map(|i| scalar_names[*i].clone()).collect::<Vec<_>>()
                )));
            }
        }

        let mut invariants = Vec::new();
        for inv in &world.invariants {
            let expr = compile_expr(inv.expression.as_ref().ok_or_else(|| SpatialError::Validation(format!("invariant {} missing expression", inv.id)))?)?;
            let diss = match &inv.dissipation { Some(s) => Some(compile_expr(s)?), None => None };
            let ext = match &inv.external_power { Some(s) => Some(compile_expr(s)?), None => None };
            invariants.push(CompiledInvariant { id: inv.id.clone(), expr, dissipation: diss, external_power: ext });
        }

        Ok(CoreProgram {
            world, scalar_index, scalar_names, scalar_units, entities, entity_index, k,
            odes, forces, algebraics, discretes, events, invariants, method, pairs, unpaired_scalar_vars,
        })
    }

    pub fn initial_state(&self, options: &SimOptions) -> Result<SimState> {
        let mut scalars = BTreeMap::new();
        for (i, name) in self.scalar_names.iter().enumerate() {
            let s = &self.world.state.scalars[i];
            let val = if let Some(v) = options.scalar_overrides.get(name) {
                *v
            } else if let Some(v) = s.initial {
                to_si(v, &s.unit)?
            } else {
                return Err(SpatialError::UnknownState(format!("state.{name}: initial value unknown; supply an explicit override/scenario")));
            };
            if !val.is_finite() { return Err(SpatialError::NonFinite(format!("state.{name}"))); }
            if let Some([lo, hi]) = s.bounds {
                let si_lo = to_si(lo, &s.unit)?; let si_hi = to_si(hi, &s.unit)?;
                if val < si_lo || val > si_hi { return Err(SpatialError::Validation(format!("state.{name} initial {val} outside bounds"))); }
            }
            scalars.insert(name.clone(), val);
        }
        let mut discrete = BTreeMap::new();
        for d in &self.world.state.discrete {
            let v = d.initial.clone().ok_or_else(|| SpatialError::UnknownState(format!("discrete.{}: initial value unknown", d.name)))?;
            discrete.insert(d.name.clone(), v);
        }
        let mut entity_pos = BTreeMap::new();
        let mut entity_vel = BTreeMap::new();
        let mut entity_extra_force = BTreeMap::new();
        for e in &self.world.entities {
            if !self.entity_index.contains_key(&e.id) { continue; }
            let pos = if let Some(p) = e.position.as_ref().and_then(|q| q.value) {
                let scale = Unit::parse(&e.position.as_ref().unwrap().unit)?.scale;
                Vec3::from_array(p).scale(scale).to_array()
            } else {
                e.transform.translation
            };
            if pos.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite(format!("entity {} position", e.id))); }
            let vel = match e.linear_velocity.as_ref().and_then(|q| q.value) {
                Some(v) => {
                    let scale = Unit::parse(&e.linear_velocity.as_ref().unwrap().unit)?.scale;
                    Vec3::from_array(v).scale(scale).to_array()
                }
                None => return Err(SpatialError::UnknownState(format!("entity `{}`: initial linear velocity unknown; supply an explicit scenario", e.id))),
            };
            if vel.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite(format!("entity {} velocity", e.id))); }
            entity_pos.insert(e.id.clone(), pos);
            entity_vel.insert(e.id.clone(), vel);
            entity_extra_force.insert(e.id.clone(), [0.0, 0.0, 0.0]);
        }
        let mut state = SimState {
            time: 0.0, scalars, discrete, controls: BTreeMap::new(), entity_pos, entity_vel, entity_extra_force,
            rng_state: options.seed ^ self.world.backend.seed,
        };
        // Controls with known initial values become active.
        for c in &self.world.controls {
            if let Some(v) = c.value {
                let si = to_si(v, &c.unit)?;
                if let Some(lo) = c.min { if v < lo { return Err(SpatialError::Validation(format!("control {} initial below min", c.name))); } }
                if let Some(hi) = c.max { if v > hi { return Err(SpatialError::Validation(format!("control {} initial above max", c.name))); } }
                state.controls.insert(c.name.clone(), si);
            }
        }
        // Initial algebraic and discrete updates.
        self.apply_algebraic_and_discrete(&mut state)?;
        Ok(state)
    }

    pub fn state_vector(&self, state: &SimState) -> Result<Vec<f64>> {
        let mut y = vec![0.0; self.k];
        for (i, name) in self.scalar_names.iter().enumerate() {
            y[i] = *state.scalars.get(name).ok_or_else(|| SpatialError::UnknownState(format!("state.{name} missing")))?;
        }
        for ent in &self.entities {
            let pos = state.entity_pos.get(&ent.id).ok_or_else(|| SpatialError::UnknownState(format!("entity {} position missing", ent.id)))?;
            let vel = state.entity_vel.get(&ent.id).ok_or_else(|| SpatialError::UnknownState(format!("entity {} velocity missing", ent.id)))?;
            for c in 0..3 { y[ent.pos_start + c] = pos[c]; y[ent.vel_start + c] = vel[c]; }
        }
        if y.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite("state vector".into())); }
        Ok(y)
    }

    pub fn state_from_vector(&self, base: &SimState, y: &[f64], time: f64) -> Result<SimState> {
        let mut s = base.clone();
        s.time = time;
        for (i, name) in self.scalar_names.iter().enumerate() { s.scalars.insert(name.clone(), y[i]); }
        for ent in &self.entities {
            s.entity_pos.insert(ent.id.clone(), [y[ent.pos_start], y[ent.pos_start + 1], y[ent.pos_start + 2]]);
            s.entity_vel.insert(ent.id.clone(), [y[ent.vel_start], y[ent.vel_start + 1], y[ent.vel_start + 2]]);
        }
        Ok(s)
    }

    fn base_env(&self, state: &SimState, t: f64) -> Result<EvalEnv> {
        let mut env = EvalEnv::new();
        env.insert("t".into(), Value::Scalar(t));
        env.insert("time".into(), Value::Scalar(t));
        for (name, v) in &state.scalars { env.insert(name.clone(), Value::Scalar(*v)); }
        for (name, v) in &state.discrete {
            let val = match v {
                DiscreteValue::Bool(b) => Value::Bool(*b),
                DiscreteValue::Int(i) => Value::Scalar(*i as f64),
                DiscreteValue::Text(_) => Value::Scalar(0.0),
            };
            env.insert(name.clone(), val);
        }
        for (name, v) in &state.controls { env.insert(name.clone(), Value::Scalar(*v)); }
        for p in &self.world.parameters {
            match p.value {
                Some(v) => { env.insert(p.name.clone(), Value::Scalar(to_si(v, &p.unit)?)); }
                None => {}
            }
        }
        Ok(env)
    }

    fn mechanism_env(&self, m_target: Option<&str>, params: &[(String, Option<f64>, f64, String)], bindings: &BTreeMap<String, String>, state: &SimState, t: f64, dt: f64) -> Result<EvalEnv> {
        let mut env = self.base_env(state, t)?;
        if let Some(target) = m_target {
            if target != "global" {
                if let Some(pos) = state.entity_pos.get(target) {
                    let pv = Vec3::from_array(*pos);
                    env.insert("pos".into(), Value::Vec3(pv));
                    env.insert("position".into(), Value::Vec3(pv));
                }
                if let Some(vel) = state.entity_vel.get(target) {
                    let vv = Vec3::from_array(*vel);
                    env.insert("vel".into(), Value::Vec3(vv));
                    env.insert("velocity".into(), Value::Vec3(vv));
                }
                if let Some(e) = self.world.entity(target) {
                    if let Some(mass) = &e.mass {
                        if let Some(v) = mass.value { env.insert("mass".into(), Value::Scalar(to_si(v, &mass.unit)?)); }
                    }
                }
                env.insert("gravity".into(), Value::Vec3(Vec3::from_array(self.world.backend.gravity)));
                env.insert("dt".into(), Value::Scalar(dt));
            }
        }
        for (name, val, scale, _unit) in params {
            match val {
                Some(v) => { env.insert(name.clone(), Value::Scalar(v * scale)); }
                None => {
                    // Local mechanism parameter unknown: only an error if referenced; remove global fallback
                    // and let evaluation report unknown if used.
                    env.remove(name);
                }
            }
        }
        for (local, source) in bindings {
            if let Some(v) = env.get(source).copied() {
                env.insert(local.clone(), v);
            } else if matches!(source.as_str(), "pos" | "position" | "vel" | "velocity" | "mass" | "force" | "acc" | "gravity" | "time") {
                return Err(SpatialError::UnknownState(format!("binding `{local}` -> `{source}` is unavailable for mechanism target")));
            } else {
                return Err(SpatialError::UnknownState(format!("binding `{local}` -> `{source}`: source value unknown")));
            }
        }
        Ok(env)
    }

    fn derivative_vector(&self, state: &SimState, t: f64) -> Result<Vec<f64>> {
        let mut dy = vec![0.0; self.k];
        for ode in &self.odes {
            let env = self.mechanism_env(None, &ode.params, &BTreeMap::new(), state, t, self.world.backend.dt)?;
            if let Some(app) = &ode.applicability {
                let cond = app.eval_bool(&env).map_err(|e| self.map_unknown(e, &ode.id))?;
                if !cond { continue; }
            }
            for (idx, expr) in &ode.derivatives {
                let v = expr.eval_scalar(&env).map_err(|e| self.map_unknown(e, &ode.id))?;
                dy[*idx] += v;
            }
        }
        for ent in &self.entities {
            let vel = state.entity_vel.get(&ent.id).ok_or_else(|| SpatialError::UnknownState(format!("entity {} vel missing", ent.id)))?;
            for c in 0..3 { dy[ent.pos_start + c] = vel[c]; }
            let mut force = Vec3::from_array(*state.entity_extra_force.get(&ent.id).unwrap_or(&[0.0, 0.0, 0.0]));
            if let Some(e) = self.world.entity(&ent.id) {
                if let Some(ext) = &e.external_force {
                    if let Some(v) = ext.value {
                        let scale = Unit::parse(&ext.unit)?.scale;
                        force = force.add(Vec3::from_array(v).scale(scale));
                    }
                }
            }
            for fm in &self.forces {
                if fm.target != ent.id { continue; }
                let env = self.mechanism_env(Some(&ent.id), &fm.params, &BTreeMap::new(), state, t, self.world.backend.dt)?;
                if let Some(app) = &fm.applicability {
                    let cond = app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))?;
                    if !cond { continue; }
                }
                let f = fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?;
                force = force.add(f);
            }
            let acc = force.scale(1.0 / ent.mass);
            for c in 0..3 { dy[ent.vel_start + c] = [acc.x, acc.y, acc.z][c]; }
        }
        if dy.iter().any(|v| !v.is_finite()) {
            return Err(SpatialError::NonFinite("derivative evaluation".into()));
        }
        Ok(dy)
    }

    fn map_unknown(&self, e: SpatialError, mech: &str) -> SpatialError {
        match e {
            SpatialError::UnknownVariable(v) => {
                if self.world.parameters.iter().any(|p| p.name == v) || self.world.controls.iter().any(|c| c.name == v) || self.world.state.scalars.iter().any(|s| s.name == v) {
                    SpatialError::UnknownState(format!("mechanism `{mech}` references `{v}` whose value is unknown"))
                } else {
                    SpatialError::UnknownVariable(v)
                }
            }
            other => other,
        }
    }

    fn acceleration_for_pair(&self, pos_idx: usize, vel_idx: usize, acc_exprs: &[Expr], state: &SimState, t: f64) -> Result<f64> {
        // Find contributing ODE mechanisms and evaluate their acceleration expressions including applicability/params.
        let mut total = 0.0;
        let mut found = 0usize;
        for ode in &self.odes {
            let hits: Vec<&Expr> = ode.derivatives.iter().filter(|(i, _)| *i == vel_idx).map(|(_, e)| e).collect();
            if hits.is_empty() { continue; }
            found += 1;
            let env = self.mechanism_env(None, &ode.params, &BTreeMap::new(), state, t, self.world.backend.dt)?;
            if let Some(app) = &ode.applicability {
                if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &ode.id))? { continue; }
            }
            for e in hits {
                total += e.eval_scalar(&env).map_err(|err| self.map_unknown(err, &ode.id))?;
            }
        }
        let _ = (pos_idx, acc_exprs);
        if found == 0 {
            for e in acc_exprs { total += e.eval_scalar(&self.base_env(state, t)?)?; }
        }
        Ok(total)
    }

    fn apply_step_raw(&self, state: &SimState, h: f64) -> Result<SimState> {
        let t0 = state.time;
        let y0 = self.state_vector(state)?;
        match self.method.as_str() {
            "rk4" => {
                let k1 = self.derivative_vector(state, t0)?;
                let y2: Vec<f64> = y0.iter().zip(&k1).map(|(a, b)| a + 0.5 * h * b).collect();
                let s2 = self.state_from_vector(state, &y2, t0 + 0.5 * h)?;
                let k2 = self.derivative_vector(&s2, t0 + 0.5 * h)?;
                let y3: Vec<f64> = y0.iter().zip(&k2).map(|(a, b)| a + 0.5 * h * b).collect();
                let s3 = self.state_from_vector(state, &y3, t0 + 0.5 * h)?;
                let k3 = self.derivative_vector(&s3, t0 + 0.5 * h)?;
                let y4: Vec<f64> = y0.iter().zip(&k3).map(|(a, b)| a + h * b).collect();
                let s4 = self.state_from_vector(state, &y4, t0 + h)?;
                let k4 = self.derivative_vector(&s4, t0 + h)?;
                let mut y = vec![0.0; self.k];
                for i in 0..self.k {
                    y[i] = y0[i] + h / 6.0 * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]);
                }
                if y.iter().any(|v| !v.is_finite()) { return Err(SpatialError::Numerical("RK4 produced non-finite state".into())); }
                self.state_from_vector(state, &y, t0 + h)
            }
            "semi_implicit" => {
                let mut y = y0.clone();
                // Scalars in position/velocity pairs.
                for (&pos_idx, (vel_idx, acc_exprs, _)) in &self.pairs {
                    let a = self.acceleration_for_pair(pos_idx, *vel_idx, acc_exprs, state, t0)?;
                    let v_new = y[*vel_idx] + h * a;
                    y[*vel_idx] = v_new;
                    y[pos_idx] = y[pos_idx] + h * v_new;
                }
                // Entity particles.
                for ent in &self.entities {
                    let vel_old = Vec3::new(y[ent.vel_start], y[ent.vel_start + 1], y[ent.vel_start + 2]);
                    let pos_old = Vec3::new(y[ent.pos_start], y[ent.pos_start + 1], y[ent.pos_start + 2]);
                    let mut s_tmp = self.state_from_vector(state, &y, t0)?;
                    let mut force = Vec3::from_array(*state.entity_extra_force.get(&ent.id).unwrap_or(&[0.0, 0.0, 0.0]));
                    if let Some(e) = self.world.entity(&ent.id) {
                        if let Some(ext) = &e.external_force {
                            if let Some(v) = ext.value { force = force.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
                        }
                    }
                    for fm in &self.forces {
                        if fm.target != ent.id { continue; }
                        let env = self.mechanism_env(Some(&ent.id), &fm.params, &BTreeMap::new(), &s_tmp, t0, self.world.backend.dt)?;
                        if let Some(app) = &fm.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))? { continue; } }
                        force = force.add(fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?);
                    }
                    let acc = force.scale(1.0 / ent.mass);
                    let vel_new = vel_old.add(acc.scale(h));
                    let pos_new = pos_old.add(vel_new.scale(h));
                    y[ent.vel_start] = vel_new.x; y[ent.vel_start + 1] = vel_new.y; y[ent.vel_start + 2] = vel_new.z;
                    y[ent.pos_start] = pos_new.x; y[ent.pos_start + 1] = pos_new.y; y[ent.pos_start + 2] = pos_new.z;
                    let _ = &mut s_tmp;
                }
                if y.iter().any(|v| !v.is_finite()) { return Err(SpatialError::Numerical("semi-implicit step produced non-finite state".into())); }
                self.state_from_vector(state, &y, t0 + h)
            }
            "verlet" => {
                let mut y = y0.clone();
                let mut a_old = vec![0.0; self.k];
                let mut a_new = vec![0.0; self.k];
                // Scalars.
                for (&pos_idx, (vel_idx, acc_exprs, _)) in &self.pairs {
                    let a0 = self.acceleration_for_pair(pos_idx, *vel_idx, acc_exprs, state, t0)?;
                    a_old[pos_idx] = a0;
                    let x_new = y[pos_idx] + h * y[*vel_idx] + 0.5 * h * h * a0;
                    y[pos_idx] = x_new;
                }
                // Entity positions.
                for ent in &self.entities {
                    let mut s_tmp = self.state_from_vector(state, &y, t0)?;
                    let mut a0v = Vec3::ZERO;
                    let mut force = Vec3::from_array(*state.entity_extra_force.get(&ent.id).unwrap_or(&[0.0, 0.0, 0.0]));
                    if let Some(e) = self.world.entity(&ent.id) {
                        if let Some(ext) = &e.external_force {
                            if let Some(v) = ext.value { force = force.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
                        }
                    }
                    for fm in &self.forces {
                        if fm.target != ent.id { continue; }
                        let env = self.mechanism_env(Some(&ent.id), &fm.params, &BTreeMap::new(), &s_tmp, t0, self.world.backend.dt)?;
                        if let Some(app) = &fm.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))? { continue; } }
                        force = force.add(fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?);
                    }
                    a0v = force.scale(1.0 / ent.mass);
                    let pos = Vec3::new(y[ent.pos_start], y[ent.pos_start + 1], y[ent.pos_start + 2]);
                    let vel = Vec3::new(y[ent.vel_start], y[ent.vel_start + 1], y[ent.vel_start + 2]);
                    let pos_new = pos.add(vel.scale(h)).add(a0v.scale(0.5 * h * h));
                    y[ent.pos_start] = pos_new.x; y[ent.pos_start + 1] = pos_new.y; y[ent.pos_start + 2] = pos_new.z;
                    let _ = &mut s_tmp;
                }
                // Evaluate new accelerations at predicted positions with old velocities for damping.
                let s_pred = self.state_from_vector(state, &y, t0 + h)?;
                for (&pos_idx, (vel_idx, acc_exprs, _)) in &self.pairs {
                    let a1 = self.acceleration_for_pair(pos_idx, *vel_idx, acc_exprs, &s_pred, t0 + h)?;
                    a_new[pos_idx] = a1;
                    let v_old = y0[*vel_idx];
                    y[*vel_idx] = v_old + 0.5 * h * (a_old[pos_idx] + a1);
                }
                for ent in &self.entities {
                    let mut s_tmp = s_pred.clone();
                    let vel_old = Vec3::new(y0[ent.vel_start], y0[ent.vel_start + 1], y0[ent.vel_start + 2]);
                    let mut force = Vec3::from_array(*state.entity_extra_force.get(&ent.id).unwrap_or(&[0.0, 0.0, 0.0]));
                    if let Some(e) = self.world.entity(&ent.id) {
                        if let Some(ext) = &e.external_force {
                            if let Some(v) = ext.value { force = force.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
                        }
                    }
                    for fm in &self.forces {
                        if fm.target != ent.id { continue; }
                        let env = self.mechanism_env(Some(&ent.id), &fm.params, &BTreeMap::new(), &s_tmp, t0 + h, self.world.backend.dt)?;
                        if let Some(app) = &fm.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))? { continue; } }
                        force = force.add(fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?);
                    }
                    let a0 = {
                        let mut s0 = state.clone();
                        let f0 = self.entity_force(&ent.id, state, t0)?;
                        f0.scale(1.0 / ent.mass) // overwritten below by a_old? use stored not available; recompute cheaply
                    };
                    let _ = a0;
                    let a1v = force.scale(1.0 / ent.mass);
                    // Recompute a0v exactly (stateless forces only depend on old state which is `state`).
                    let a0v = {
                        let mut s0 = state.clone();
                        let _ = &mut s0;
                        let mut f = Vec3::from_array(*state.entity_extra_force.get(&ent.id).unwrap_or(&[0.0, 0.0, 0.0]));
                        if let Some(e) = self.world.entity(&ent.id) {
                            if let Some(ext) = &e.external_force {
                                if let Some(v) = ext.value { f = f.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
                            }
                        }
                        for fm in &self.forces {
                            if fm.target != ent.id { continue; }
                            let env = self.mechanism_env(Some(&ent.id), &fm.params, &BTreeMap::new(), state, t0, self.world.backend.dt)?;
                            if let Some(app) = &fm.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))? { continue; } }
                            f = f.add(fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?);
                        }
                        f.scale(1.0 / ent.mass)
                    };
                    let vel_new = vel_old.add(a0v.add(a1v).scale(0.5 * h));
                    y[ent.vel_start] = vel_new.x; y[ent.vel_start + 1] = vel_new.y; y[ent.vel_start + 2] = vel_new.z;
                    let _ = &mut s_tmp;
                }
                if y.iter().any(|v| !v.is_finite()) { return Err(SpatialError::Numerical("verlet step produced non-finite state".into())); }
                self.state_from_vector(state, &y, t0 + h)
            }
            other => Err(SpatialError::Unsupported(format!("unknown method {other}"))),
        }
    }

    fn entity_force(&self, id: &str, state: &SimState, t: f64) -> Result<Vec3> {
        let mut f = Vec3::from_array(*state.entity_extra_force.get(id).unwrap_or(&[0.0, 0.0, 0.0]));
        if let Some(e) = self.world.entity(id) {
            if let Some(ext) = &e.external_force {
                if let Some(v) = ext.value { f = f.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
            }
        }
        for fm in &self.forces {
            if fm.target != id { continue; }
            let env = self.mechanism_env(Some(id), &fm.params, &BTreeMap::new(), state, t, self.world.backend.dt)?;
            if let Some(app) = &fm.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &fm.id))? { continue; } }
            f = f.add(fm.expr.eval_vec(&env).map_err(|e| self.map_unknown(e, &fm.id))?);
        }
        Ok(f)
    }

    fn event_guard(&self, ev: &CompiledEvent, state: &SimState) -> Result<Option<f64>> {
        let env = self.mechanism_env(None, &[], &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
        if let Some(margin) = ev.guard.guard_margin(&env)? {
            Ok(Some(margin))
        } else {
            let b = ev.guard.eval_bool(&env).map_err(|e| self.map_unknown(e, &ev.id))?;
            Ok(Some(if b { -1.0 } else { 1.0 }))
        }
    }

    fn apply_effects(&self, effects: &[(EffectTarget, Expr, String)], state: &mut SimState, t: f64) -> Result<()> {
        let env = self.mechanism_env(None, &[], &BTreeMap::new(), state, t, self.world.backend.dt)?;
        for (target, expr, mode) in effects {
            match target {
                EffectTarget::Scalar(idx) => {
                    let v = expr.eval_scalar(&env)?;
                    let name = &self.scalar_names[*idx];
                    let new_val = if mode == "add" { state.scalars.get(name).copied().unwrap_or(0.0) + v } else { v };
                    if !new_val.is_finite() { return Err(SpatialError::NonFinite(format!("event effect on {name}"))); }
                    state.scalars.insert(name.clone(), new_val);
                }
                EffectTarget::Discrete(name, dtype) => {
                    let out = expr.eval(&env)?;
                    let dv = match dtype.as_str() {
                        "bool" => DiscreteValue::Bool(out.as_bool()?),
                        "int" => DiscreteValue::Int(out.as_scalar("int effect")?.round() as i64),
                        _ => return Err(SpatialError::Type(format!("event effect cannot assign text discrete `{name}`"))),
                    };
                    state.discrete.insert(name.clone(), dv);
                }
            }
        }
        Ok(())
    }

    fn apply_algebraic_and_discrete(&self, state: &mut SimState) -> Result<()> {
        let mut sorted_alg: Vec<&CompiledAlgebraic> = self.algebraics.iter().collect();
        sorted_alg.sort_by(|a, b| (a.priority, &a.id).cmp(&(b.priority, &b.id)));
        for alg in sorted_alg {
            let env = self.mechanism_env(None, &alg.params, &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
            if let Some(app) = &alg.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &alg.id))? { continue; } }
            for (idx, expr) in &alg.equations {
                let v = expr.eval_scalar(&env).map_err(|e| self.map_unknown(e, &alg.id))?;
                if !v.is_finite() { return Err(SpatialError::NonFinite(format!("algebraic {}", alg.id))); }
                state.scalars.insert(self.scalar_names[*idx].clone(), v);
            }
        }
        let mut sorted: Vec<&CompiledDiscrete> = self.discretes.iter().collect();
        sorted.sort_by(|a, b| (a.priority, &a.id).cmp(&(b.priority, &b.id)));
        for d in sorted {
            let env = self.mechanism_env(None, &d.params, &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
            if let Some(app) = &d.applicability { if !app.eval_bool(&env).map_err(|e| self.map_unknown(e, &d.id))? { continue; } }
            for (target, expr) in &d.equations {
                match target {
                    EffectTarget::Scalar(idx) => {
                        let v = expr.eval_scalar(&env).map_err(|e| self.map_unknown(e, &d.id))?;
                        state.scalars.insert(self.scalar_names[*idx].clone(), v);
                    }
                    EffectTarget::Discrete(name, dtype) => {
                        let out = expr.eval(&env)?;
                        let dv = match dtype.as_str() {
                            "bool" => DiscreteValue::Bool(out.as_bool()?),
                            "int" => DiscreteValue::Int(out.as_scalar("int update")?.round() as i64),
                            _ => return Err(SpatialError::Type("discrete text update unsupported".into())),
                        };
                        state.discrete.insert(name.clone(), dv);
                    }
                }
            }
        }
        Ok(())
    }

    /// Advance the world by exactly one decision/backend step `dt` (split into substeps internally).
    pub fn step(&self, state: &SimState, dt: f64, events_out: &mut Vec<EventRecord>) -> Result<SimState> {
        if !dt.is_finite() || dt <= 0.0 { return Err(SpatialError::Validation(format!("dt must be > 0, got {dt}"))); }
        if dt > 1.0 { return Err(SpatialError::Budget("single step dt > 1.0 s rejected by bounded substepping".into())); }
        let substeps = self.world.backend.substeps.max(1);
        let h = dt / (substeps as f64);
        let mut cur = state.clone();
        for _ in 0..substeps {
            cur = self.step_substep(&cur, h, events_out)?;
        }
        cur.time = state.time + dt;
        self.apply_algebraic_and_discrete(&mut cur)?;
        Ok(cur)
    }

    fn step_substep(&self, state: &SimState, h: f64, events_out: &mut Vec<EventRecord>) -> Result<SimState> {
        let t0 = state.time;
        let t1 = t0 + h;
        // Gather event margins at the start.
        let mut prev_guards: Vec<Option<f64>> = Vec::with_capacity(self.events.len());
        for ev in &self.events { prev_guards.push(self.event_guard(ev, state)?); }
        let mut cur = state.clone();
        let mut elapsed = 0.0;
        let mut iterations = 0usize;
        loop {
            iterations += 1;
            if iterations > 32 { return Err(SpatialError::Event("too many event iterations in one substep".into())); }
            let remaining = h - elapsed;
            if remaining <= 1e-15 { break; }
            let cand_time = t0 + h;
            let mut cand = self.apply_step_raw(&cur, remaining)?;
            cand.time = cand_time;
            // Find earliest triggering event (margin crosses from >0 to <=0).
            let mut best: Option<(f64, usize)> = None;
            for (i, ev) in self.events.iter().enumerate() {
                let m_prev = prev_guards[i];
                let m_cand = self.event_guard(ev, &cand)?;
                if let (Some(mp), Some(mc)) = (m_prev, m_cand) {
                    if mp > 0.0 && mc <= 0.0 {
                        // Bisection for the root time from cur state.
                        let mut lo = 0.0f64;
                        let mut hi = remaining;
                        for _ in 0..48 {
                            let mid = 0.5 * (lo + hi);
                            let mut s_mid = self.apply_step_raw(&cur, mid)?;
                            s_mid.time = cur.time + mid;
                            let mm = self.event_guard(ev, &s_mid)?.unwrap_or(1.0);
                            if mm > 0.0 { lo = mid; } else { hi = mid; }
                        }
                        let root_t = cur.time + hi;
                        match best {
                            Some((bt, bi)) if bt < root_t - 1e-15 || ((bt - root_t).abs() <= 1e-15 && (self.events[bi].priority > ev.priority || (self.events[bi].priority == ev.priority && self.events[bi].id <= ev.id))) => {}
                            _ => best = Some((root_t, i)),
                        }
                    }
                }
            }
            if let Some((root_t, i)) = best {
                let tau = (root_t - cur.time).max(0.0);
                let mut at_root = self.apply_step_raw(&cur, tau)?;
                at_root.time = root_t;
                let ev = &self.events[i];
                let mut effects: Vec<(EffectTarget, Expr, String)> = ev.effects.iter().map(|e| (e.target.clone(), e.expr.clone(), e.mode.clone())).collect();
                effects.sort_by(|a, b| format!("{:?}", a.0).cmp(&format!("{:?}", b.0)));
                self.apply_effects(&effects, &mut at_root, root_t)?;
                events_out.push(EventRecord { time: root_t, mechanism_id: ev.id.clone(), frame_index: None });
                // After effects, reset guard baseline: event can only fire again after becoming false.
                prev_guards[i] = self.event_guard(ev, &at_root)?;
                cur = at_root;
                elapsed = (root_t - t0).max(0.0);
                // Recompute other guards at cur as new baseline for this substep continuation.
                for (j, ev2) in self.events.iter().enumerate() {
                    if j != i { prev_guards[j] = self.event_guard(ev2, &cur)?; }
                }
                continue;
            } else {
                for (i, ev) in self.events.iter().enumerate() {
                    prev_guards[i] = self.event_guard(ev, &cand)?;
                }
                cur = cand;
                break;
            }
        }
        cur.time = t1;
        Ok(cur)
    }

    pub fn eval_world_expr(&self, state: &SimState, src: &str) -> Result<Value> {
        let expr = Expr::parse(src)?;
        let env = self.mechanism_env(None, &[], &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
        expr.eval(&env).map_err(|e| self.map_unknown(e, "world-expression"))
    }

    pub fn evaluate_invariants(&self, state: &SimState) -> Result<BTreeMap<String, f64>> {
        let env = self.mechanism_env(None, &[], &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
        let mut out = BTreeMap::new();
        for inv in &self.invariants {
            let v = inv.expr.eval_scalar(&env)?;
            out.insert(inv.id.clone(), v);
        }
        Ok(out)
    }

    pub fn evaluate_power_terms(&self, state: &SimState) -> Result<(BTreeMap<String, f64>, BTreeMap<String, f64>)> {
        let env = self.mechanism_env(None, &[], &BTreeMap::new(), state, state.time, self.world.backend.dt)?;
        let mut diss = BTreeMap::new();
        let mut ext = BTreeMap::new();
        for inv in &self.invariants {
            if let Some(e) = &inv.dissipation { diss.insert(inv.id.clone(), e.eval_scalar(&env)?); }
            if let Some(e) = &inv.external_power { ext.insert(inv.id.clone(), e.eval_scalar(&env)?); }
        }
        Ok((diss, ext))
    }

    pub fn evaluate_guard_values(&self, state: &SimState) -> Result<BTreeMap<String, Option<f64>>> {
        let mut out = BTreeMap::new();
        for ev in &self.events { out.insert(ev.id.clone(), self.event_guard(ev, state)?); }
        Ok(out)
    }

    pub fn simulate(&self, initial: &SimState, dt: f64, steps: usize) -> Result<Trajectory> {
        if steps > self.world.backend.max_steps {
            return Err(SpatialError::Budget(format!("requested {steps} steps exceeds max_steps {}", self.world.backend.max_steps)));
        }
        let mut frames = Vec::with_capacity(steps + 1);
        let mut events = Vec::new();
        let mut state = initial.clone();
        frames.push(FrameRecord { time: state.time, invariants: self.evaluate_invariants(&state)?, guard_values: self.evaluate_guard_values(&state)?, state: state.clone() });
        for _ in 0..steps {
            let before = events.len();
            let prev_time = state.time;
            state = self.step(&state, dt, &mut events)?;
            let idx = frames.len();
            for ev in &mut events[before..] { if ev.frame_index.is_none() { ev.frame_index = Some(idx); } }
            let _ = prev_time;
            frames.push(FrameRecord { time: state.time, invariants: self.evaluate_invariants(&state)?, guard_values: self.evaluate_guard_values(&state)?, state: state.clone() });
        }
        Ok(Trajectory { frames, events, method: self.method.clone(), dt, substeps: self.world.backend.substeps })
    }

    /// Apply a typed action from the world action catalogue to a state.
    pub fn apply_action(&self, state: &mut SimState, action_id: &str, value: Option<f64>, discrete: Option<DiscreteValue>) -> Result<()> {
        let spec = self.world.actions.iter().find(|a| a.id == action_id || a.name.as_deref() == Some(action_id))
            .ok_or_else(|| SpatialError::Validation(format!("unknown action `{action_id}`")))?;
        let action_scale = Unit::parse(&spec.unit)?.scale;
        let input = value.or(spec.value);
        match spec.kind {
            ActionKind::Noop => {}
            ActionKind::SetScalar => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_scalar missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires a value", spec.id)))?;
                check_bounds(spec, v)?;
                let si = v * action_scale;
                let state_spec = self.world.state.scalars.iter().find(|s| &s.name == target).ok_or_else(|| SpatialError::Validation(format!("scalar {target} unknown")))?;
                if let Some([lo, hi]) = state_spec.bounds { let sl = to_si(lo, &state_spec.unit)?; let sh = to_si(hi, &state_spec.unit)?; if si < sl || si > sh { return Err(SpatialError::Validation(format!("action {} value out of state bounds", spec.id))); } }
                state.scalars.insert(target.clone(), si);
            }
            ActionKind::SetControl => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_control missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires a value", spec.id)))?;
                check_bounds(spec, v)?;
                let ctrl = self.world.controls.iter().find(|c| &c.name == target).ok_or_else(|| SpatialError::Validation(format!("control {target} unknown")))?;
                if let Some(lo) = ctrl.min { if v < lo { return Err(SpatialError::Validation(format!("control {target} below min"))); } }
                if let Some(hi) = ctrl.max { if v > hi { return Err(SpatialError::Validation(format!("control {target} above max"))); } }
                state.controls.insert(target.clone(), v * action_scale);
            }
            ActionKind::SetDiscrete => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_discrete missing target".into()))?;
                let dv = discrete.or_else(|| spec.discrete_value.clone()).ok_or_else(|| SpatialError::Validation(format!("action {} requires a discrete value", spec.id)))?;
                let dspec = self.world.state.discrete.iter().find(|d| &d.name == target).ok_or_else(|| SpatialError::Validation(format!("discrete {target} unknown")))?;
                let matches_type = matches!((dspec.dtype.as_str(), &dv), ("bool", DiscreteValue::Bool(_)) | ("int", DiscreteValue::Int(_)) | ("text", DiscreteValue::Text(_)));
                if !matches_type { return Err(SpatialError::Validation(format!("action {} discrete value type mismatch", spec.id))); }
                state.discrete.insert(target.clone(), dv);
            }
            ActionKind::ApplyImpulse => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("impulse missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires a value", spec.id)))?;
                check_bounds(spec, v)?;
                let j = v * action_scale;
                let ent = self.entities.iter().find(|e| &e.id == target).ok_or_else(|| SpatialError::Validation(format!("entity {target} is not dynamic in core backend")))?;
                let comp = spec.component.as_deref().ok_or_else(|| SpatialError::Validation(format!("action {} requires component", spec.id)))?;
                let ci = axis_index(comp)?;
                let vel = state.entity_vel.entry(target.clone()).or_insert([0.0; 3]);
                vel[ci] += j / ent.mass;
            }
            ActionKind::SetVelocity => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_velocity missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires a value", spec.id)))?;
                check_bounds(spec, v)?;
                let vel_si = v * action_scale;
                let comp = spec.component.as_deref().ok_or_else(|| SpatialError::Validation(format!("action {} requires component", spec.id)))?;
                let ci = axis_index(comp)?;
                let vel = state.entity_vel.entry(target.clone()).or_insert([0.0; 3]);
                vel[ci] = vel_si;
            }
            ActionKind::SetForce => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_force missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires a value", spec.id)))?;
                check_bounds(spec, v)?;
                let f_si = v * action_scale;
                let comp = spec.component.as_deref().ok_or_else(|| SpatialError::Validation(format!("action {} requires component", spec.id)))?;
                let ci = axis_index(comp)?;
                let f = state.entity_extra_force.entry(target.clone()).or_insert([0.0; 3]);
                f[ci] = f_si;
            }
        }
        Ok(())
    }
}

fn check_bounds(spec: &ActionSpec, v: f64) -> Result<()> {
    if !v.is_finite() { return Err(SpatialError::NonFinite(format!("action {} value", spec.id))); }
    if let Some(lo) = spec.min { if v < lo { return Err(SpatialError::Validation(format!("action {} value {v} below min {lo}", spec.id))); } }
    if let Some(hi) = spec.max { if v > hi { return Err(SpatialError::Validation(format!("action {} value {v} above max {hi}", spec.id))); } }
    Ok(())
}

fn axis_index(comp: &str) -> Result<usize> {
    match comp { "x" => Ok(0), "y" => Ok(1), "z" => Ok(2), _ => Err(SpatialError::Validation(format!("unknown component `{comp}`"))) }
}

#[derive(Debug, Clone, Default)]
pub struct SimOptions {
    /// Explicit scenario overrides for scalar state variables, in SI canonical units.
    pub scalar_overrides: BTreeMap<String, f64>,
    /// Explicit parameter overrides, interpreted as value in the parameter's declared unit.
    pub parameter_overrides: BTreeMap<String, f64>,
    pub seed: u64,
}

impl SimOptions {
    pub fn with_parameter(mut self, name: &str, value_in_declared_unit: f64) -> SimOptions {
        self.parameter_overrides.insert(name.into(), value_in_declared_unit);
        self
    }
    pub fn with_scalar(mut self, name: &str, value_si: f64) -> SimOptions {
        self.scalar_overrides.insert(name.into(), value_si);
        self
    }
}

pub fn apply_parameter_overrides(world: &World, overrides: &BTreeMap<String, f64>) -> Result<Arc<World>> {
    if overrides.is_empty() { return Ok(Arc::new(world.clone())); }
    let mut w = world.clone();
    for (name, value) in overrides {
        let p = w.parameters.iter_mut().find(|p| &p.name == name)
            .ok_or_else(|| SpatialError::Validation(format!("parameter override for unknown parameter `{name}`")))?;
        if let (Some(lo), Some(hi)) = (p.min, p.max) {
            if *value < lo || *value > hi { return Err(SpatialError::Validation(format!("parameter {name} override {value} outside declared bounds [{lo},{hi}]"))); }
        }
        p.value = Some(*value);
        p.provenance = ProvenanceKind::Conditional;
    }
    Ok(Arc::new(w))
}
