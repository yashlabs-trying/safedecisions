use crate::geom::{Shape, Vec3};
use crate::integrate::{CoreProgram, FrameRecord, SimState, Trajectory};
use crate::model::*;
use crate::relationships::evaluate_relationship;
use crate::validate::{validate_world, Severity};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Violation {
    pub category: String,
    /// "numerical_candidate", "model_candidate", "representational", or "mixed".
    pub origin: String,
    pub time: f64,
    pub frame_index: Option<usize>,
    pub target: String,
    pub message: String,
    pub magnitude: Option<f64>,
    pub tolerance: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConsistencyReport {
    pub violations: Vec<Violation>,
    pub metrics: BTreeMap<String, f64>,
    pub frames_checked: usize,
    pub first_violation_time: Option<f64>,
    pub extrapolation_warnings: Vec<String>,
    pub energy_residuals: Vec<f64>,
    pub momentum_residuals: Vec<f64>,
    pub constraint_residuals: Vec<f64>,
}

impl ConsistencyReport {
    pub fn is_clean(&self) -> bool { self.violations.is_empty() }
    pub fn count(&self, category: &str) -> usize { self.violations.iter().filter(|v| v.category == category).count() }
}

#[derive(Debug, Clone)]
pub struct MonitorConfig {
    pub check_energy: bool,
    pub check_momentum: bool,
    pub check_constraints: bool,
    pub check_relationships: bool,
    pub check_extrapolation: bool,
    pub numerical_energy_scale: f64,
}

impl Default for MonitorConfig {
    fn default() -> Self {
        MonitorConfig { check_energy: true, check_momentum: true, check_constraints: true, check_relationships: true, check_extrapolation: true, numerical_energy_scale: 0.0 }
    }
}

/// Inspect static model defects that are detectable internally (dimensional,
/// geometric, provenance, stale certificates). Wrong-but-internally-consistent
/// parameters are NOT detectable here and are reported elsewhere by independent tests.
pub fn check_world_defects(world: &World) -> Vec<Violation> {
    let mut out = Vec::new();
    match validate_world(world, false) {
        Err(e) => out.push(Violation {
            category: "schema".into(), origin: "representational".into(), time: 0.0, frame_index: None,
            target: "world".into(), message: e.to_string(), magnitude: None, tolerance: None,
        }),
        Ok(issues) => {
            for i in issues {
                let category = match i.code.as_str() {
                    "dimension_mismatch" | "expression_error" | "action_unit_mismatch" | "mass_unit" | "inertia_unit" | "distance_unit" => "dimensional",
                    "invalid_geometry" | "invalid_inertia" | "unnormalized_rotation" | "invalid_transform" | "inconsistent_pose" | "frame_hierarchy" => "geometric",
                    "unknown_provenance_with_value" | "missing_value" => "provenance",
                    "stale_certificate" => "stale_certificate",
                    "non_finite" | "non_positive_mass" | "invalid_friction" | "invalid_restitution" | "invalid_density" | "out_of_bounds" | "invalid_bounds" | "invalid_tolerance" => "physical_admissibility",
                    "double_gravity" | "method_not_supported" | "unsupported_method" | "unknown_binding" | "unknown_effect_target" | "unknown_derivative_target" => "mechanism_consistency",
                    _ => "schema",
                };
                out.push(Violation {
                    category: category.into(),
                    origin: "representational".into(),
                    time: 0.0,
                    frame_index: None,
                    target: i.target,
                    message: format!("{}: {}", i.code, i.message),
                    magnitude: None,
                    tolerance: None,
                });
                let _ = i.severity == Severity::Warning;
            }
        }
    }
    out
}

fn entity_positions(world: &World, state: &SimState) -> HashMap<String, Vec3> {
    let mut map = HashMap::new();
    for e in &world.entities {
        if let Some(p) = state.entity_pos.get(&e.id) { map.insert(e.id.clone(), Vec3::from_array(*p)); }
        else if let Some(p) = e.position.as_ref().and_then(|q| q.value) { map.insert(e.id.clone(), Vec3::from_array(p)); }
        else { map.insert(e.id.clone(), e.transform.translation_vec()); }
    }
    map
}

fn eval_invariants_at(program: &CoreProgram, state: &SimState) -> BTreeMap<String, f64> {
    program.evaluate_invariants(state).unwrap_or_default()
}

/// Monitor a core trajectory for physical and numerical consistency.
pub fn monitor_core_trajectory(world: &World, program: &CoreProgram, traj: &Trajectory, config: &MonitorConfig) -> ConsistencyReport {
    let mut violations = Vec::new();
    let mut metrics = BTreeMap::new();
    let mut energy_residuals = Vec::new();
    let mut momentum_residuals = Vec::new();
    let mut constraint_residuals = Vec::new();
    let mut extrapolation_warnings = Vec::new();
    let mut first_time: Option<f64> = None;

    // Static defects (stale certs / impossible declarations) are also surfaced.
    for mut v in check_world_defects(world) { v.origin = "representational".into(); if first_time.is_none() { first_time = Some(0.0); } violations.push(v); }

    // Validate each frame.
    for (fi, frame) in traj.frames.iter().enumerate() {
        if !frame.time.is_finite() {
            violations.push(Violation { category: "non_finite".into(), origin: "numerical_candidate".into(), time: frame.time, frame_index: Some(fi), target: "time".into(), message: "non-finite simulation time".into(), magnitude: None, tolerance: None });
        }
        if fi > 0 && (frame.time - traj.frames[fi - 1].time) < -1e-12 {
            violations.push(Violation { category: "event_order".into(), origin: "representational".into(), time: frame.time, frame_index: Some(fi), target: "time".into(), message: "time moved backwards".into(), magnitude: Some(frame.time - traj.frames[fi - 1].time), tolerance: Some(0.0) });
        }
        for (name, v) in &frame.state.scalars {
            if !v.is_finite() {
                violations.push(Violation { category: "non_finite".into(), origin: "numerical_candidate".into(), time: frame.time, frame_index: Some(fi), target: format!("state.{name}"), message: "non-finite scalar state".into(), magnitude: None, tolerance: None });
            }
            if let Some(s) = world.state.scalars.iter().find(|s| &s.name == name) {
                if let Some([lo, hi]) = s.bounds {
                    let scale = crate::units::Unit::parse(&s.unit).map(|u| u.scale).unwrap_or(1.0);
                    let (slo, shi) = (lo * scale, hi * scale);
                    if *v < slo - 1e-9 * shi.abs().max(1.0) || *v > shi + 1e-9 * shi.abs().max(1.0) {
                        violations.push(Violation { category: "impossible_state".into(), origin: "numerical_candidate".into(), time: frame.time, frame_index: Some(fi), target: format!("state.{name}"), message: format!("state {v} outside declared bounds [{slo},{shi}]"), magnitude: Some(*v), tolerance: Some(shi) });
                    }
                }
            }
        }
        for (id, pos) in &frame.state.entity_pos {
            if pos.iter().any(|v| !v.is_finite()) {
                violations.push(Violation { category: "non_finite".into(), origin: "numerical_candidate".into(), time: frame.time, frame_index: Some(fi), target: format!("entity.{id}.pos"), message: "non-finite entity position".into(), magnitude: None, tolerance: None });
            }
        }
        if let Some(v) = frame.guard_values.values().find(|v| v.map(|x| !x.is_finite()).unwrap_or(false)) {
            let _ = v;
            violations.push(Violation { category: "non_finite".into(), origin: "numerical_candidate".into(), time: frame.time, frame_index: Some(fi), target: "guard".into(), message: "non-finite event guard margin".into(), magnitude: None, tolerance: None });
        }
    }

    // Event ordering.
    for w in traj.events.windows(2) {
        if w[1].time < w[0].time - 1e-12 {
            violations.push(Violation { category: "event_order".into(), origin: "representational".into(), time: w[1].time, frame_index: w[1].frame_index, target: w[1].mechanism_id.clone(), message: format!("events out of order: {} at {} after {} at {}", w[1].mechanism_id, w[1].time, w[0].mechanism_id, w[0].time), magnitude: Some(w[0].time - w[1].time), tolerance: Some(1e-12) });
        }
    }
    for ev in &traj.events {
        if let Some(fi) = ev.frame_index {
            if fi < traj.frames.len() {
                let t_frame = traj.frames[fi].time;
                let prev = if fi > 0 { traj.frames[fi - 1].time } else { 0.0 };
                if ev.time < prev - 1e-12 || ev.time > t_frame + 1e-12 {
                    violations.push(Violation { category: "event_order".into(), origin: "representational".into(), time: ev.time, frame_index: Some(fi), target: ev.mechanism_id.clone(), message: "event time outside owning interval".into(), magnitude: None, tolerance: None });
                }
            }
        }
    }

    // Invariants (energy, momentum, mass, custom).
    let mut energy_invariants: Vec<&InvariantSpec> = Vec::new();
    let mut momentum_invariants: Vec<&InvariantSpec> = Vec::new();
    for inv in &world.invariants {
        if inv.kind == "energy" { energy_invariants.push(inv); }
        if inv.kind == "momentum" { momentum_invariants.push(inv); }
    }
    let powers: Vec<(BTreeMap<String, f64>, BTreeMap<String, f64>)> = traj.frames.iter().map(|f| program.evaluate_power_terms(&f.state).unwrap_or_default()).collect();
    if config.check_energy {
        for inv in energy_invariants {
            let mut max_res = 0.0f64;
            let mut max_e = 1.0f64;
            for i in 1..traj.frames.len() {
                let Some(e0) = traj.frames[i - 1].invariants.get(&inv.id) else { continue; };
                let Some(e1) = traj.frames[i].invariants.get(&inv.id) else { continue; };
                let dt = traj.frames[i].time - traj.frames[i - 1].time;
                let ext0 = powers[i - 1].1.get(&inv.id).copied().unwrap_or(0.0);
                let ext1 = powers[i].1.get(&inv.id).copied().unwrap_or(0.0);
                let diss0 = powers[i - 1].0.get(&inv.id).copied().unwrap_or(0.0);
                let diss1 = powers[i].0.get(&inv.id).copied().unwrap_or(0.0);
                let expected_work = 0.5 * ((ext0 - diss0) + (ext1 - diss1)) * dt;
                let residual = (e1 - e0) - expected_work;
                energy_residuals.push(residual);
                max_res = max_res.max(residual.abs());
                max_e = max_e.max(e1.abs()).max(e0.abs());
                let tol = inv.tolerance + inv.relative_tolerance * max_e;
                if residual.abs() > tol {
                    let origin = if residual.abs() <= tol * 8.0 && config.numerical_energy_scale <= 0.0 { "numerical_candidate" } else if config.numerical_energy_scale > 0.0 && residual.abs() <= config.numerical_energy_scale { "numerical_candidate" } else { "model_or_numerical" };
                    violations.push(Violation { category: "energy_balance".into(), origin: origin.into(), time: traj.frames[i].time, frame_index: Some(i), target: inv.id.clone(), message: format!("energy change residual {residual:.6e} exceeds tolerance {tol:.6e} (isolated={}, dissipation={}, external={})", inv.isolated, inv.dissipation.is_some(), inv.external_power.is_some()), magnitude: Some(residual), tolerance: Some(tol) });
                    if first_time.is_none() { first_time = Some(traj.frames[i].time); }
                }
            }
            metrics.insert(format!("energy_max_abs_residual.{}", inv.id), max_res);
            metrics.insert(format!("energy_relative_residual.{}", inv.id), max_res / max_e.max(1e-12));
        }
    }
    if config.check_momentum {
        for inv in momentum_invariants {
            let mut max_res = 0.0f64;
            let mut max_p = 1.0f64;
            for i in 1..traj.frames.len() {
                let Some(p0) = traj.frames[i - 1].invariants.get(&inv.id) else { continue; };
                let Some(p1) = traj.frames[i].invariants.get(&inv.id) else { continue; };
                let residual = p1 - p0;
                momentum_residuals.push(residual);
                max_res = max_res.max(residual.abs());
                max_p = max_p.max(p1.abs()).max(p0.abs());
                let tol = inv.tolerance + inv.relative_tolerance * max_p;
                if inv.isolated && residual.abs() > tol {
                    violations.push(Violation { category: "momentum_balance".into(), origin: "model_or_numerical".into(), time: traj.frames[i].time, frame_index: Some(i), target: inv.id.clone(), message: format!("isolated momentum residual {residual:.6e} exceeds tolerance {tol:.6e}"), magnitude: Some(residual), tolerance: Some(tol) });
                    if first_time.is_none() { first_time = Some(traj.frames[i].time); }
                }
            }
            metrics.insert(format!("momentum_max_abs_residual.{}", inv.id), max_res);
            metrics.insert(format!("momentum_relative_residual.{}", inv.id), max_res / max_p.max(1e-12));
        }
    }
    for inv in &world.invariants {
        if inv.kind == "custom" && inv.isolated {
            let id = &inv.id;
            let vals: Vec<f64> = traj.frames.iter().filter_map(|f| f.invariants.get(id).copied()).collect();
            if let Some(&v0) = vals.first() {
                let mut max_e = 1.0f64;
                for (k, v) in vals.iter().enumerate() {
                    max_e = max_e.max(v.abs()).max(v0.abs());
                    let tol = inv.tolerance + inv.relative_tolerance * max_e;
                    if (v - v0).abs() > tol {
                        violations.push(Violation { category: "invariant".into(), origin: "model_or_numerical".into(), time: traj.frames[k].time, frame_index: Some(k), target: id.clone(), message: format!("custom invariant drifted from {v0} to {v} (tol {tol})"), magnitude: Some(v - v0), tolerance: Some(tol) });
                        if first_time.is_none() { first_time = Some(traj.frames[k].time); }
                    }
                }
            }
        }
    }

    // Constraints.
    if config.check_constraints {
        for c in &world.constraints {
            if !c.active { continue; }
            match c.kind {
                ConstraintKind::JointDistance => {
                    let (Some(a), Some(b)) = (&c.entity_a, &c.entity_b) else { continue; };
                    let Some(target_q) = &c.distance else { continue; };
                    let Some(target) = target_q.value else { continue; };
                    let scale = crate::units::Unit::parse(&target_q.unit).map(|u| u.scale).unwrap_or(1.0);
                    let target_si = target * scale;
                    for (fi, frame) in traj.frames.iter().enumerate() {
                        let (Some(pa), Some(pb)) = (frame.state.entity_position(a), frame.state.entity_position(b)) else { continue; };
                        let d = pa.distance(pb);
                        let residual = d - target_si;
                        constraint_residuals.push(residual);
                        if residual.abs() > c.tolerance {
                            violations.push(Violation { category: "constraint_violation".into(), origin: "model_or_numerical".into(), time: frame.time, frame_index: Some(fi), target: c.id.clone(), message: format!("joint distance {d:.6} m deviates from {target_si:.6} m by {residual:.6e} (tol {})", c.tolerance), magnitude: Some(residual), tolerance: Some(c.tolerance) });
                            if first_time.is_none() { first_time = Some(frame.time); }
                        }
                    }
                }
                ConstraintKind::Custom => {
                    let Some(src) = &c.expr else { continue; };
                    let Ok(expr) = crate::expr::Expr::parse(src) else { continue; };
                    for (fi, frame) in traj.frames.iter().enumerate() {
                        let mut env = crate::expr::EvalEnv::new();
                        env.insert("t".into(), crate::expr::Value::Scalar(frame.time));
                        for (name, v) in &frame.state.scalars { env.insert(name.clone(), crate::expr::Value::Scalar(*v)); }
                        for (name, v) in &frame.state.discrete {
                            let val = match v { DiscreteValue::Bool(b) => crate::expr::Value::Bool(*b), DiscreteValue::Int(i) => crate::expr::Value::Scalar(*i as f64), DiscreteValue::Text(_) => crate::expr::Value::Scalar(0.0) };
                            env.insert(name.clone(), val);
                        }
                        for (name, v) in &frame.state.controls { env.insert(name.clone(), crate::expr::Value::Scalar(*v)); }
                        for p in &world.parameters { if let Some(v) = p.value { if let Ok(u) = crate::units::Unit::parse(&p.unit) { env.insert(p.name.clone(), crate::expr::Value::Scalar(v * u.scale)); } } }
                        if let Ok(holds) = expr.eval_bool(&env) {
                            if !holds {
                                violations.push(Violation { category: "constraint_violation".into(), origin: "model_candidate".into(), time: frame.time, frame_index: Some(fi), target: c.id.clone(), message: format!("custom constraint `{src}` false"), magnitude: None, tolerance: Some(c.tolerance) });
                                if first_time.is_none() { first_time = Some(frame.time); }
                            }
                        }
                    }
                }
                _ => {}
            }
        }
    }

    // Relationships from geometric convention.
    if config.check_relationships {
        for rel in &world.relationships {
            for (fi, frame) in traj.frames.iter().enumerate() {
                let positions = entity_positions(world, &frame.state);
                if let Ok(res) = evaluate_relationship(world, rel, &positions) {
                    if !res.holds {
                        let tol = rel.tolerance.unwrap_or(1e-3);
                        if res.margin < -tol {
                            violations.push(Violation { category: "broken_relationship".into(), origin: "model_candidate".into(), time: frame.time, frame_index: Some(fi), target: rel.id.clone(), message: format!("{} no longer holds: {}", rel.relation, res.detail), magnitude: Some(res.margin), tolerance: Some(tol) });
                            if first_time.is_none() { first_time = Some(frame.time); }
                        }
                    }
                }
            }
        }
    }

    // Extrapolation beyond validation scope.
    if config.check_extrapolation {
        if let Some(horizon) = world.validation_scope.horizon_s {
            if let Some(last) = traj.frames.last() {
                if last.time > horizon + 1e-12 {
                    extrapolation_warnings.push(format!("trajectory duration {:.3}s exceeds declared validated horizon {:.3}s", last.time, horizon));
                    violations.push(Violation { category: "extrapolation".into(), origin: "model_candidate".into(), time: horizon, frame_index: None, target: "validation_scope.horizon_s".into(), message: format!("prediction beyond validated horizon {horizon:.3}s"), magnitude: Some(last.time - horizon), tolerance: Some(0.0) });
                    if first_time.is_none() { first_time = Some(horizon); }
                }
            }
        }
        for p in &world.parameters {
            if let Some([lo, hi]) = world.validation_scope.parameter_ranges.get(&p.name) {
                if let Some(v) = p.value {
                    let scale = crate::units::Unit::parse(&p.unit).map(|u| u.scale).unwrap_or(1.0);
                    if v * scale < *lo || v * scale > *hi {
                        extrapolation_warnings.push(format!("parameter {} = {} outside validated range {:?}", p.name, v, [lo, hi]));
                        violations.push(Violation { category: "extrapolation".into(), origin: "model_candidate".into(), time: 0.0, frame_index: None, target: format!("parameter.{}", p.name), message: "parameter outside validated range".into(), magnitude: Some(v * scale), tolerance: None });
                    }
                }
            }
        }
        for m in &world.mechanisms {
            if let Some(horizon) = m.validation_scope.horizon_s {
                if let Some(last) = traj.frames.last() {
                    if last.time > horizon + 1e-12 {
                        extrapolation_warnings.push(format!("mechanism {} used beyond validated horizon {:.3}s", m.id, horizon));
                    }
                }
            }
        }
    }

    metrics.insert("frames".into(), traj.frames.len() as f64);
    metrics.insert("events".into(), traj.events.len() as f64);
    metrics.insert("violations".into(), violations.len() as f64);
    ConsistencyReport {
        violations, metrics, frames_checked: traj.frames.len(), first_violation_time: first_time,
        extrapolation_warnings, energy_residuals, momentum_residuals, constraint_residuals,
    }
}

/// Compare two trajectories at matched frame indices; returns per-state max absolute errors.
pub fn compare_trajectories(a: &Trajectory, b: &Trajectory) -> BTreeMap<String, f64> {
    let mut out = BTreeMap::new();
    let n = a.frames.len().min(b.frames.len());
    for i in 0..n {
        let fa: &FrameRecord = &a.frames[i];
        let fb: &FrameRecord = &b.frames[i];
        for (k, va) in &fa.state.scalars {
            if let Some(vb) = fb.state.scalars.get(k) {
                let e = out.entry(format!("scalar.{k}")).or_insert(0.0);
                *e = f64::max(*e, (va - vb).abs());
            }
        }
        for (id, pa) in &fa.state.entity_pos {
            if let Some(pb) = fb.state.entity_pos.get(id) {
                let e = out.entry(format!("entity.{id}.pos")).or_insert(0.0);
                *e = f64::max(*e, Vec3::from_array(*pa).distance(Vec3::from_array(*pb)));
            }
        }
        for (id, va) in &fa.state.entity_vel {
            if let Some(vb) = fb.state.entity_vel.get(id) {
                let e = out.entry(format!("entity.{id}.vel")).or_insert(0.0);
                *e = f64::max(*e, Vec3::from_array(*va).distance(Vec3::from_array(*vb)));
            }
        }
    }
    out
}

/// Estimate local numerical error by comparing a run at dt with one at dt/2.
pub fn timestep_convergence_error(program: &CoreProgram, initial: &SimState, total_time: f64, dt: f64, steps: usize) -> crate::error::Result<BTreeMap<String, f64>> {
    let coarse = program.simulate(initial, dt, steps)?;
    let fine = program.simulate(initial, total_time / (steps as f64 * 2.0), steps * 2)?;
    Ok(compare_trajectories(&coarse, &fine))
}

/// Check non-penetration using sphere approximations for overlapping dynamic entities.
pub fn check_nonpenetration(world: &World, positions: &HashMap<String, Vec3>, tolerance: f64) -> Vec<Violation> {
    let mut out = Vec::new();
    let dynamics: Vec<&Entity> = world.entities.iter().filter(|e| matches!(e.kind, EntityKind::RigidBody | EntityKind::Kinematic | EntityKind::Static)).collect();
    for i in 0..dynamics.len() {
        for j in i + 1..dynamics.len() {
            let (a, b) = (dynamics[i], dynamics[j]);
            if a.kind == EntityKind::Static && b.kind == EntityKind::Static { continue; }
            let Some(sa) = &a.geometry else { continue; };
            let Some(sb) = &b.geometry else { continue; };
            if matches!(sa, Shape::Plane { .. }) || matches!(sb, Shape::Plane { .. }) { continue; }
            let pa = positions.get(&a.id).copied().unwrap_or_else(|| a.transform.translation_vec());
            let pb = positions.get(&b.id).copied().unwrap_or_else(|| b.transform.translation_vec());
            let penetration = sa.bounding_radius() + sb.bounding_radius() - pa.distance(pb);
            if penetration > tolerance {
                out.push(Violation { category: "interpenetration".into(), origin: "model_or_numerical".into(), time: 0.0, frame_index: None, target: format!("{}|{}", a.id, b.id), message: format!("bounding-sphere penetration {penetration:.6} m exceeds tolerance {tolerance:.6} m"), magnitude: Some(penetration), tolerance: Some(tolerance) });
            }
        }
    }
    out
}
