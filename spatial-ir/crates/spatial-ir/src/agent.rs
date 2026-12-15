use crate::consistency::{check_nonpenetration, Violation};
use crate::error::{Result, SpatialError};
use crate::geom::Vec3;
use crate::integrate::{apply_parameter_overrides, CoreProgram, EventRecord, FrameRecord, SimOptions, SimState, Trajectory};
use crate::model::*;
use crate::relationships::evaluate_relationship;
use crate::units::Unit;
use crate::validate::{missing_information, validate_world, ValidationIssue};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};
use std::sync::Arc;

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ActionRequest {
    pub id: String,
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default)]
    pub discrete: Option<DiscreteValue>,
}

impl ActionRequest {
    pub fn new(id: &str) -> Self { ActionRequest { id: id.into(), value: None, discrete: None } }
    pub fn with_value(id: &str, value: f64) -> Self { ActionRequest { id: id.into(), value: Some(value), discrete: None } }
    pub fn with_discrete(id: &str, discrete: DiscreteValue) -> Self { ActionRequest { id: id.into(), value: None, discrete: Some(discrete) } }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Observation {
    pub time: f64,
    pub values: BTreeMap<String, f64>,
    pub schema: Vec<String>,
    pub noisy: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Explanations {
    pub time_before: f64,
    pub time_after: f64,
    pub dt: f64,
    pub integrator: String,
    pub substeps: usize,
    pub ownership: String,
    pub mechanisms: Vec<String>,
    pub events: Vec<(f64, String)>,
    pub actions_applied: Vec<String>,
    pub constraints_ok: bool,
    pub diagnostics: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConstraintCheck {
    pub id: String,
    pub kind: String,
    pub holds: bool,
    pub residual: Option<f64>,
    pub tolerance: f64,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConstraintReport {
    pub ok: bool,
    pub checks: Vec<ConstraintCheck>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UncertaintyReport {
    pub entries: Vec<UncertaintyEntry>,
    pub unknown_quantities: Vec<String>,
    pub missing_information: Vec<String>,
    pub validated_against: Vec<String>,
    pub validation_limitations: Vec<String>,
    pub extrapolation_risk: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StepOutcome {
    pub time: f64,
    pub reward: Option<f64>,
    pub terminated: bool,
    pub events: Vec<(f64, String)>,
    pub constraints_ok: bool,
    pub explanation: Explanations,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Snapshot {
    pub time: f64,
    pub state: SimState,
    pub rng: u64,
    /// Fingerprint of the world/mechanism revision that produced this snapshot.
    #[serde(default)]
    pub world_fingerprint: String,
}

/// Headless agent-facing environment over the internal core backend.
pub struct AgentEnv {
    world: Arc<World>,
    program: Arc<CoreProgram>,
    state: SimState,
    rng: u64,
    last_explain: Explanations,
    validation_issues: Vec<ValidationIssue>,
}

fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9E3779B97F4A7C15);
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D049BB133111EB);
    x ^ (x >> 31)
}

impl AgentEnv {
    pub fn from_world(world: World, options: &SimOptions) -> Result<AgentEnv> {
        let effective = apply_parameter_overrides(&world, &options.parameter_overrides)?;
        let validation_issues = validate_world(&effective, false)?;
        let errors: Vec<_> = validation_issues.iter().filter(|i| i.severity == crate::validate::Severity::Error).collect();
        if !errors.is_empty() {
            return Err(SpatialError::Validation(errors.iter().map(|e| e.to_string()).collect::<Vec<_>>().join("; ")));
        }
        let program = Arc::new(CoreProgram::compile(effective.clone())?);
        let state = program.initial_state(options)?;
        Ok(AgentEnv {
            world: effective, program, state, rng: options.seed, last_explain: Explanations::default(), validation_issues,
        })
    }

    pub fn from_json(text: &str, options: &SimOptions) -> Result<AgentEnv> {
        let world = World::from_json(text)?;
        AgentEnv::from_world(world, options)
    }

    pub fn world(&self) -> &World { &self.world }
    pub fn program(&self) -> &CoreProgram { &self.program }
    pub fn state(&self) -> &SimState { &self.state }
    pub fn validation_issues(&self) -> &[ValidationIssue] { &self.validation_issues }

    pub fn load_world(world: World, options: &SimOptions) -> Result<AgentEnv> { AgentEnv::from_world(world, options) }

    /// Agent-visible observation computed only from declared observable observation schemas.
    /// Privileged internal state is never returned here automatically.
    pub fn observe(&self) -> Result<Observation> {
        let mut values = BTreeMap::new();
        let mut schema = Vec::new();
        let mut noisy = false;
        for obs in &self.world.observations {
            if !obs.observable { continue; }
            let scale = Unit::parse(&obs.unit)?.scale;
            let raw_si: Option<f64> = match obs.kind.as_str() {
                "scalar" => {
                    let Some(t) = &obs.target else { continue; };
                    if let Some(v) = self.state.scalars.get(t) { Some(*v) }
                    else if let Some(v) = self.state.controls.get(t) { Some(*v) }
                    else if let Some(d) = self.state.discrete.get(t) {
                        match d { DiscreteValue::Bool(b) => Some(if *b { 1.0 } else { 0.0 }), DiscreteValue::Int(i) => Some(*i as f64), DiscreteValue::Text(_) => None }
                    } else { None }
                }
                "entity_position" => {
                    let Some(t) = &obs.target else { continue; };
                    let Some(p) = self.state.entity_pos.get(t) else { continue; };
                    match obs.property.as_deref().unwrap_or("x") {
                        "x" => Some(p[0]), "y" => Some(p[1]), "z" => Some(p[2]),
                        "norm" => Some(Vec3::from_array(*p).norm()),
                        other => return Err(SpatialError::Validation(format!("observation {}: unknown position property `{other}`", obs.id))),
                    }
                }
                "entity_velocity" => {
                    let Some(t) = &obs.target else { continue; };
                    let Some(p) = self.state.entity_vel.get(t) else { continue; };
                    match obs.property.as_deref().unwrap_or("x") {
                        "x" => Some(p[0]), "y" => Some(p[1]), "z" => Some(p[2]),
                        "norm" => Some(Vec3::from_array(*p).norm()),
                        other => return Err(SpatialError::Validation(format!("observation {}: unknown velocity property `{other}`", obs.id))),
                    }
                }
                "entity_discrete" => {
                    let Some(t) = &obs.target else { continue; };
                    let p: &String = obs.property.as_ref().unwrap_or(t);
                    self.state.discrete.get(p).map(|d| match d { DiscreteValue::Bool(b) => if *b { 1.0 } else { 0.0 }, DiscreteValue::Int(i) => *i as f64, DiscreteValue::Text(_) => f64::NAN })
                }
                other => return Err(SpatialError::Unsupported(format!("observation kind `{other}` is not supported"))),
            };
            let Some(si) = raw_si else {
                // Unknown observation value is omitted from the schema value map and noted via NaN-free absence.
                values.insert(obs.id.clone(), f64::NAN);
                schema.push(obs.id.clone());
                continue;
            };
            if !si.is_finite() { return Err(SpatialError::NonFinite(format!("observation {}", obs.id))); }
            let mut in_unit = si / scale;
            if let Some(noise) = &obs.noise {
                let std = noise.std.or_else(|| noise.relative.and_then(|r| Some(r * in_unit.abs()))).unwrap_or(0.0);
                if std > 0.0 {
                    noisy = true;
                    let key = self.state.time.to_bits() ^ self.rng;
                    let u1 = ((splitmix64(key) >> 11) as f64) / ((1u64 << 53) as f64);
                    let u2 = ((splitmix64(key.wrapping_add(0x9E37)) >> 11) as f64) / ((1u64 << 53) as f64);
                    let u1 = u1.max(1e-15);
                    let z = (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos();
                    in_unit += std * z;
                }
            }
            values.insert(obs.id.clone(), in_unit);
            schema.push(obs.id.clone());
        }
        Ok(Observation { time: self.state.time, values, schema, noisy })
    }

    pub fn available_actions(&self) -> &[ActionSpec] { &self.world.actions }

    pub fn privileged_state(&self) -> &SimState { &self.state }

    pub fn snapshot(&self) -> Snapshot { Snapshot { time: self.state.time, state: self.state.clone(), rng: self.rng, world_fingerprint: world_fingerprint(&self.world) } }
    pub fn restore(&mut self, snap: &Snapshot) -> Result<()> {
        if !snap.time.is_finite() { return Err(SpatialError::NonFinite("snapshot time".into())); }
        if !snap.world_fingerprint.is_empty() && snap.world_fingerprint != world_fingerprint(&self.world) {
            return Err(SpatialError::StaleCertificate(format!("snapshot was produced by a different world/mechanism revision ({})", snap.world_fingerprint)));
        }
        self.state = snap.state.clone();
        self.rng = snap.rng;
        Ok(())
    }
    pub fn fork(&self) -> AgentEnv {
        AgentEnv {
            world: Arc::clone(&self.world), program: Arc::clone(&self.program), state: self.state.clone(),
            rng: self.rng, last_explain: self.last_explain.clone(), validation_issues: self.validation_issues.clone(),
        }
    }

    pub fn step(&mut self, requests: &[ActionRequest], dt: f64) -> Result<StepOutcome> {
        let t_before = self.state.time;
        let mut applied = Vec::new();
        for req in requests {
            self.program.apply_action(&mut self.state, &req.id, req.value, req.discrete.clone())?;
            applied.push(req.id.clone());
        }
        let mut events: Vec<EventRecord> = Vec::new();
        let next = self.program.step(&self.state, dt, &mut events)?;
        self.state = next;
        self.rng = splitmix64(self.rng ^ self.state.time.to_bits());
        let events_simple: Vec<(f64, String)> = events.iter().map(|e| (e.time, e.mechanism_id.clone())).collect();
        let constraints = self.evaluate_constraints()?;
        let reward = match &self.world.reward {
            Some(src) => Some(self.program.eval_world_expr(&self.state, src)?.as_scalar("reward")?),
            None => None,
        };
        let terminated = match &self.world.termination {
            Some(src) => self.program.eval_world_expr(&self.state, src)?.as_bool()?,
            None => false,
        };
        let mechanisms: Vec<String> = self.world.mechanisms.iter().filter(|m| m.enabled).map(|m| m.id.clone()).collect();
        let explain = Explanations {
            time_before: t_before, time_after: self.state.time, dt, integrator: self.world.backend.method.clone(),
            substeps: self.world.backend.substeps, ownership: format!("{}/{}", self.world.backend.kind, self.world.backend.method),
            mechanisms, events: events_simple.clone(), actions_applied: applied, constraints_ok: constraints.ok,
            diagnostics: Vec::new(),
        };
        self.last_explain = explain.clone();
        Ok(StepOutcome { time: self.state.time, reward, terminated, events: events_simple, constraints_ok: constraints.ok, explanation: explain })
    }

    /// Open-loop rollout on a fork; self is not mutated.
    pub fn simulate(&self, action_sequence: &[Vec<ActionRequest>], dt: f64) -> Result<Trajectory> {
        let mut env = self.fork();
        let mut frames: Vec<FrameRecord> = Vec::new();
        let mut events: Vec<EventRecord> = Vec::new();
        frames.push(FrameRecord { time: env.state.time, state: env.state.clone(), invariants: env.program.evaluate_invariants(&env.state)?, guard_values: env.program.evaluate_guard_values(&env.state)? });
        for reqs in action_sequence {
            let mut step_events = Vec::new();
            for r in reqs { env.program.apply_action(&mut env.state, &r.id, r.value, r.discrete.clone())?; }
            env.state = env.program.step(&env.state, dt, &mut step_events)?;
            let fi = frames.len();
            let mut evs = step_events;
            for ev in &mut evs { if ev.frame_index.is_none() { ev.frame_index = Some(fi); } }
            events.extend(evs);
            frames.push(FrameRecord { time: env.state.time, state: env.state.clone(), invariants: env.program.evaluate_invariants(&env.state)?, guard_values: env.program.evaluate_guard_values(&env.state)? });
        }
        Ok(Trajectory { frames, events, method: env.world.backend.method.clone(), dt, substeps: env.world.backend.substeps })
    }

    pub fn batch_simulate(&self, plans: &[Vec<Vec<ActionRequest>>], dt: f64) -> Result<Vec<Trajectory>> {
        plans.iter().map(|plan| self.simulate(plan, dt)).collect()
    }

    pub fn evaluate_constraints(&self) -> Result<ConstraintReport> {
        let mut checks = Vec::new();
        let mut ok = true;
        let positions: HashMap<String, Vec3> = self.state.entity_pos.iter().map(|(k, v)| (k.clone(), Vec3::from_array(*v))).collect();
        for c in &self.world.constraints {
            if !c.active { continue; }
            match c.kind {
                ConstraintKind::JointDistance => {
                    let (Some(a), Some(b)) = (&c.entity_a, &c.entity_b) else { continue; };
                    let Some(dq) = &c.distance else { continue; };
                    let Some(dtarget) = dq.value else { continue; };
                    let scale = Unit::parse(&dq.unit)?.scale;
                    let target_si = dtarget * scale;
                    let (Some(pa), Some(pb)) = (positions.get(a), positions.get(b)) else { continue; };
                    let residual = pa.distance(*pb) - target_si;
                    let holds = residual.abs() <= c.tolerance;
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "joint_distance".into(), holds, residual: Some(residual), tolerance: c.tolerance, message: format!("distance {} vs target {} (residual {residual:.6e})", pa.distance(*pb), target_si) });
                }
                ConstraintKind::Custom => {
                    let Some(src) = &c.expr else { continue; };
                    let holds = self.program.eval_world_expr(&self.state, src)?.as_bool()?;
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "custom".into(), holds, residual: None, tolerance: c.tolerance, message: format!("custom constraint `{src}` = {holds}") });
                }
                ConstraintKind::NonPenetration => {
                    // Core backend has no native contact solver; report bounding-sphere penetration.
                    let violations = check_nonpenetration(&self.world, &positions, c.tolerance);
                    let holds = violations.is_empty();
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "nonpenetration".into(), holds, residual: violations.first().and_then(|v| v.magnitude), tolerance: c.tolerance, message: format!("{} bounding-sphere penetrations over tolerance", violations.len()) });
                }
                ConstraintKind::Relationship => {}
            }
        }
        for rel in &self.world.relationships {
            let res = evaluate_relationship(&self.world, rel, &positions)?;
            let tol = rel.tolerance.unwrap_or(1e-3);
            let holds = res.holds;
            if !holds { ok = false; }
            checks.push(ConstraintCheck { id: rel.id.clone(), kind: format!("relationship:{}", rel.relation), holds, residual: Some(res.margin), tolerance: tol, message: res.detail });
        }
        Ok(ConstraintReport { ok, checks })
    }

    pub fn get_uncertainty(&self) -> UncertaintyReport {
        let mut unknown = Vec::new();
        for e in &self.world.entities {
            if let Some(m) = &e.mass { if m.value.is_none() { unknown.push(format!("entity.{}.mass", e.id)); } }
            if let Some(c) = &e.collision {
                if c.friction.as_ref().map(|q| q.value.is_none()).unwrap_or(true) { unknown.push(format!("entity.{}.collision.friction", e.id)); }
                if c.restitution.as_ref().map(|q| q.value.is_none()).unwrap_or(true) { unknown.push(format!("entity.{}.collision.restitution", e.id)); }
            }
            if let Some(vel) = &e.linear_velocity { if vel.value.is_none() { unknown.push(format!("entity.{}.linear_velocity", e.id)); } }
            if let Some(av) = &e.angular_velocity { if av.value.is_none() { unknown.push(format!("entity.{}.angular_velocity", e.id)); } }
            if e.geometry.is_none() { unknown.push(format!("entity.{}.geometry", e.id)); }
        }
        for s in &self.world.state.scalars { if s.initial.is_none() { unknown.push(format!("state.{}", s.name)); } }
        for p in &self.world.parameters { if p.value.is_none() { unknown.push(format!("parameter.{}", p.name)); } }
        for m in &self.world.mechanisms { for p in &m.parameters { if p.value.is_none() { unknown.push(format!("mechanism.{}.parameter.{}", m.id, p.name)); } } }
        let mut extrapolation = Vec::new();
        if let Some(h) = self.world.validation_scope.horizon_s {
            if self.state.time > h { extrapolation.push(format!("current time {:.3}s exceeds validated horizon {:.3}s", self.state.time, h)); }
        }
        UncertaintyReport {
            entries: self.world.uncertainty.clone(),
            unknown_quantities: unknown,
            missing_information: missing_information(&self.world),
            validated_against: self.world.validation_scope.validated_against.clone(),
            validation_limitations: self.world.validation_scope.limitations.clone(),
            extrapolation_risk: extrapolation,
        }
    }

    pub fn explain_transition(&self) -> &Explanations { &self.last_explain }

    pub fn violations_from_validation(&self) -> Vec<Violation> { crate::consistency::check_world_defects(&self.world) }
}
