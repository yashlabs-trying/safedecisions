use crate::error::{Result, SpatialError};
use crate::expr::{Expr, Type, TypeEnv};
use crate::geom::{validate_inertia, Vec3};
use crate::model::*;
use crate::units::{Dimension, Unit};
use std::collections::{BTreeMap, HashMap, HashSet};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Severity { Error, Warning }

#[derive(Debug, Clone)]
pub struct ValidationIssue {
    pub severity: Severity,
    pub code: String,
    pub target: String,
    pub message: String,
}

impl std::fmt::Display for ValidationIssue {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "[{:?}] {} {}: {}", self.severity, self.code, self.target, self.message)
    }
}

pub fn unit_dim(unit: &str) -> Result<Dimension> { Ok(Unit::parse(unit)?.dim) }

pub fn check_quantity(q: &Quantity, context: &str, issues: &mut Vec<ValidationIssue>) {
    if let Err(e) = Unit::parse(&q.unit) {
        issues.push(issue("invalid_unit", context, e.to_string()));
        return;
    }
    match q.value {
        Some(v) => {
            if !v.is_finite() {
                issues.push(issue("non_finite", context, format!("value {v} is not finite")));
            }
            if q.provenance == ProvenanceKind::Unknown {
                issues.push(issue("unknown_provenance_with_value", context, "value is present but provenance is Unknown (invented value)".into()));
            }
        }
        None => {
            if q.provenance != ProvenanceKind::Unknown && q.provenance != ProvenanceKind::Conditional {
                issues.push(issue("missing_value", context, format!("value is None but provenance is {:?}", q.provenance)));
            }
        }
    }
    if let Some(u) = &q.uncertainty {
        if let Some(s) = u.std { if !s.is_finite() || s < 0.0 { issues.push(issue("invalid_uncertainty", context, "negative/non-finite std".into())); } }
        if let Some(r) = u.relative { if !r.is_finite() || r < 0.0 { issues.push(issue("invalid_uncertainty", context, "negative/non-finite relative uncertainty".into())); } }
        if let Some([a, b]) = u.interval { if a > b || !a.is_finite() || !b.is_finite() { issues.push(issue("invalid_uncertainty", context, "invalid interval".into())); } }
    }
}

pub fn issue(code: &str, target: &str, message: String) -> ValidationIssue {
    ValidationIssue { severity: Severity::Error, code: code.into(), target: target.into(), message }
}

fn warning(code: &str, target: &str, message: String) -> ValidationIssue {
    ValidationIssue { severity: Severity::Warning, code: code.into(), target: target.into(), message }
}

pub fn world_type_env(world: &World, mechanism: Option<&Mechanism>) -> TypeEnv {
    let mut env = TypeEnv::new();
    env.insert("t".into(), Type::Scalar(Dimension::T));
    env.insert("time".into(), Type::Scalar(Dimension::T));
    for s in &world.state.scalars {
        if let Ok(u) = Unit::parse(&s.unit) { env.insert(s.name.clone(), Type::Scalar(u.dim)); }
    }
    for d in &world.state.discrete {
        match d.dtype.as_str() {
            "bool" => { env.insert(d.name.clone(), Type::Bool); }
            "int" => { env.insert(d.name.clone(), Type::Scalar(Dimension::NONE)); }
            _ => { env.insert(d.name.clone(), Type::Scalar(Dimension::NONE)); }
        }
    }
    for c in &world.controls {
        if let Ok(u) = Unit::parse(&c.unit) { env.insert(c.name.clone(), Type::Scalar(u.dim)); }
    }
    for p in &world.parameters {
        if let Ok(u) = Unit::parse(&p.unit) { env.insert(p.name.clone(), Type::Scalar(u.dim)); }
    }
    if let Some(m) = mechanism {
        for p in &m.parameters {
            if let Ok(u) = Unit::parse(&p.unit) { env.insert(p.name.clone(), Type::Scalar(u.dim)); }
        }
        for v in &m.inputs {
            if let Ok(u) = Unit::parse(&v.unit) { env.insert(v.name.clone(), var_type(v, u.dim)); }
        }
        if let Some(target) = &m.target {
            if target != "global" && world.entity(target).is_some() {
                env.insert("pos".into(), Type::Vec3(Dimension::L));
                env.insert("position".into(), Type::Vec3(Dimension::L));
                env.insert("vel".into(), Type::Vec3(Dimension::VELOCITY));
                env.insert("velocity".into(), Type::Vec3(Dimension::VELOCITY));
                env.insert("acc".into(), Type::Vec3(Dimension::ACCEL));
                env.insert("ang_vel".into(), Type::Vec3(Dimension::ANGULAR_VELOCITY));
                env.insert("mass".into(), Type::Scalar(Dimension::M));
                env.insert("force".into(), Type::Vec3(Dimension::FORCE));
                env.insert("gravity".into(), Type::Vec3(Dimension::ACCEL));
                env.insert("dt".into(), Type::Scalar(Dimension::T));
            }
        }
    }
    env
}

pub fn var_type(v: &VarDecl, dim: Dimension) -> Type {
    match v.value_type.as_str() {
        "vec3" => Type::Vec3(dim),
        "bool" => Type::Bool,
        _ => Type::Scalar(dim),
    }
}

fn check_expr(source: &str, env: &TypeEnv, expected: Option<Type>, context: &str, issues: &mut Vec<ValidationIssue>) {
    match Expr::compile(source, env) {
        Ok((_, ty)) => {
            if let Some(exp) = expected {
                if ty != exp {
                    issues.push(issue("dimension_mismatch", context, format!("expected {}, got {} in `{source}`", exp.describe(), ty.describe())));
                }
            }
        }
        Err(e) => issues.push(issue("expression_error", context, format!("{e} in `{source}`"))),
    }
}

/// Validate a world against dimensional, geometric, structural and provenance rules.
pub fn validate_world(world: &World, allow_stale_certificates: bool) -> Result<Vec<ValidationIssue>> {
    let mut issues: Vec<ValidationIssue> = Vec::new();
    if !world.ir_version.starts_with("0.1") {
        issues.push(issue("ir_version", "world", format!("unsupported ir_version `{}` (expected 0.1.x)", world.ir_version)));
    }
    for (name, u) in [("length", &world.units.length), ("mass", &world.units.mass), ("time", &world.units.time), ("angle", &world.units.angle), ("temperature", &world.units.temperature)] {
        if let Err(e) = Unit::parse(u) { issues.push(issue("unit_system", name, e.to_string())); }
    }
    if !matches!(world.units.up_axis.as_str(), "Z" | "Y") {
        issues.push(issue("up_axis", "world", format!("unsupported up_axis `{}`", world.units.up_axis)));
    }
    if !matches!(world.units.handedness.as_str(), "right" | "left") {
        issues.push(issue("handedness", "world", format!("unsupported handedness `{}`", world.units.handedness)));
    }
    for (i, g) in world.backend.gravity.iter().enumerate() {
        if !g.is_finite() { issues.push(issue("non_finite", "backend.gravity", format!("component {i} is not finite"))); }
    }
    if !(world.backend.dt > 0.0) || !world.backend.dt.is_finite() {
        issues.push(issue("invalid_dt", "backend.dt", format!("dt must be finite and > 0, got {}", world.backend.dt)));
    }
    if world.backend.substeps == 0 {
        issues.push(issue("invalid_substeps", "backend", "substeps must be >= 1".into()));
    }
    if !world.backend.owns_gravity && world.backend.kind == "rapier" {
        issues.push(warning("gravity_ownership", "backend", "rapier backend does not own gravity; gravity must be supplied by a force mechanism".into()));
    }

    // Uniqueness of identifiers.
    let mut seen = HashSet::new();
    for e in &world.entities { if !seen.insert(("entity", e.id.clone())) { issues.push(issue("duplicate_id", &e.id, "duplicate entity id".into())); } }
    let mut frame_ids = HashSet::new();
    for f in &world.frames { if !frame_ids.insert(f.id.clone()) { issues.push(issue("duplicate_id", &f.id, "duplicate frame id".into())); } }
    let mut seen_mech = HashSet::new();
    for m in &world.mechanisms { if !seen_mech.insert(m.id.clone()) { issues.push(issue("duplicate_id", &m.id, "duplicate mechanism id".into())); } }
    let mut seen_action = HashSet::new();
    for a in &world.actions { if !seen_action.insert(a.id.clone()) { issues.push(issue("duplicate_id", &a.id, "duplicate action id".into())); } }
    let mut seen_scalar = HashSet::new();
    for s in &world.state.scalars { if !seen_scalar.insert(s.name.clone()) { issues.push(issue("duplicate_id", &s.name, "duplicate scalar state".into())); } }
    let mut seen_disc = HashSet::new();
    for d in &world.state.discrete { if !seen_disc.insert(d.name.clone()) { issues.push(issue("duplicate_id", &d.name, "duplicate discrete state".into())); } }
    let mut seen_ctrl = HashSet::new();
    for c in &world.controls { if !seen_ctrl.insert(c.name.clone()) { issues.push(issue("duplicate_id", &c.name, "duplicate control".into())); } }
    let mut seen_param = HashSet::new();
    for p in &world.parameters { if !seen_param.insert(p.name.clone()) { issues.push(issue("duplicate_id", &p.name, "duplicate parameter".into())); } }

    // Frames.
    let mut parents: HashMap<String, Option<String>> = HashMap::new();
    let mut locals: HashMap<String, crate::geom::Transform> = HashMap::new();
    for f in &world.frames {
        if let Some(p) = &f.parent {
            if !frame_ids.contains(p) { issues.push(issue("unknown_frame", &f.id, format!("parent frame `{p}` does not exist"))); }
        }
        if let Err(e) = f.transform.validate(&f.id) { issues.push(issue("invalid_transform", &f.id, e.to_string())); }
        parents.insert(f.id.clone(), f.parent.clone());
        locals.insert(f.id.clone(), f.transform);
    }
    if let Err(e) = crate::geom::resolve_world_transforms(&parents, &locals) {
        issues.push(issue("frame_hierarchy", "frames", e.to_string()));
    }

    // Entities.
    for e in &world.entities {
        let ctx = format!("entity:{}", e.id);
        if e.transform.validate(&ctx).err().map(|err| issues.push(issue("invalid_transform", &ctx, err.to_string()))).is_some() {}
        if let Some(p) = &e.parent {
            if !frame_ids.contains(p) {
                issues.push(issue("unknown_frame", &ctx, format!("parent `{p}` is not a declared frame")));
            }
        }
        if let Some(geometry) = &e.geometry {
            if let Err(err) = geometry.validate(&ctx) { issues.push(issue("invalid_geometry", &ctx, err.to_string())); }
        } else if matches!(e.kind, EntityKind::RigidBody | EntityKind::Static | EntityKind::Kinematic) {
            issues.push(warning("missing_geometry", &ctx, "entity has no geometry".into()));
        }
        if let Some(mass) = &e.mass {
            check_quantity(mass, &format!("{ctx}.mass"), &mut issues);
            if let Some(v) = mass.value {
                if v <= 0.0 { issues.push(issue("non_positive_mass", &ctx, format!("mass must be > 0, got {v}"))); }
                if let Ok(u) = Unit::parse(&mass.unit) {
                    if u.dim != Dimension::M { issues.push(issue("mass_unit", &ctx, format!("mass unit `{}` has dimension {}", mass.unit, u.dim))); }
                }
            }
        } else if e.kind == EntityKind::RigidBody {
            issues.push(warning("unknown_mass", &ctx, "rigid body mass is unknown".into()));
        }
        if let Some(com) = e.center_of_mass {
            if com.iter().any(|v| !v.is_finite()) { issues.push(issue("non_finite", &ctx, "center of mass not finite".into())); }
        }
        if let Some(inertia) = &e.inertia {
            if let Some(t) = &inertia.tensor {
                if let Ok(u) = Unit::parse(&inertia.unit) {
                    if u.dim != (Dimension { length: 2, mass: 1, ..Dimension::NONE }) {
                        issues.push(issue("inertia_unit", &ctx, format!("inertia unit `{}` has dimension {}", inertia.unit, u.dim)));
                    }
                    let scaled = t.map(|r| r.map(|v| v * u.scale));
                    if let Err(err) = validate_inertia(&scaled, 1e-8) { issues.push(issue("invalid_inertia", &ctx, err.to_string())); }
                } else {
                    issues.push(issue("invalid_unit", &ctx, format!("inertia unit `{}` invalid", inertia.unit)));
                }
            }
            if inertia.tensor.is_none() && inertia.provenance == ProvenanceKind::Unknown {
                // explicit unknown inertia is allowed
            }
        }
        if let Some(mat) = &e.material {
            if let Some(f) = &mat.friction { check_quantity(f, &format!("{ctx}.material.friction"), &mut issues); if let Some(v) = f.value { if v < 0.0 { issues.push(issue("invalid_friction", &ctx, "friction < 0".into())); } } }
            if let Some(r) = &mat.restitution { check_quantity(r, &format!("{ctx}.material.restitution"), &mut issues); if let Some(v) = r.value { if !(0.0..=1.0).contains(&v) { issues.push(issue("invalid_restitution", &ctx, "restitution outside [0,1]".into())); } } }
            if let Some(d) = &mat.density { check_quantity(d, &format!("{ctx}.material.density"), &mut issues); if let Some(v) = d.value { if v <= 0.0 { issues.push(issue("invalid_density", &ctx, "density <= 0".into())); } } }
            for q in [&mat.thermal_conductivity, &mat.specific_heat].into_iter().flatten() { check_quantity(q, &format!("{ctx}.material"), &mut issues); }
        }
        if let Some(col) = &e.collision {
            if let Some(f) = &col.friction { check_quantity(f, &format!("{ctx}.collision.friction"), &mut issues); }
            if let Some(r) = &col.restitution { check_quantity(r, &format!("{ctx}.collision.restitution"), &mut issues); if let Some(v) = r.value { if !(0.0..=1.0).contains(&v) { issues.push(issue("invalid_restitution", &ctx, "restitution outside [0,1]".into())); } } }
        }
        for (label, vq) in [("position", &e.position), ("linear_velocity", &e.linear_velocity), ("angular_velocity", &e.angular_velocity), ("external_force", &e.external_force)] {
            if let Some(q) = vq {
                if let Some(v) = q.value {
                    if v.iter().any(|x| !x.is_finite()) { issues.push(issue("non_finite", &ctx, format!("{label} not finite"))); }
                    if q.provenance == ProvenanceKind::Unknown { issues.push(issue("unknown_provenance_with_value", &ctx, format!("{label} value present with Unknown provenance"))); }
                }
                if let Err(err) = Unit::parse(&q.unit) { issues.push(issue("invalid_unit", &ctx, format!("{label}: {err}"))); }
            }
        }
        if let Some(o) = &e.orientation {
            if let Some(q) = o.value {
                let quat = crate::geom::Quat::new(q[0], q[1], q[2], q[3]);
                if !quat.is_finite() { issues.push(issue("non_finite", &ctx, "orientation not finite".into())); }
                else {
                    let n = quat.norm();
                    if (n - 1.0).abs() > 1e-3 { issues.push(issue("unnormalized_rotation", &ctx, format!("orientation norm is {n}"))); }
                }
            }
        }
        if let (Some(pos), true) = (&e.position, e.transform.translation != [0.0, 0.0, 0.0]) {
            if let Some(p) = pos.value {
                let d = Vec3::from_array(p).distance(e.transform.translation_vec());
                if d > 1e-6 { issues.push(issue("inconsistent_pose", &ctx, format!("position and transform.translation disagree by {d}"))); }
            }
        }
        for (name, q) in &e.internal_state { check_quantity(q, &format!("{ctx}.internal_state.{name}"), &mut issues); }
        for ev in &e.evidence { if ev.id.is_empty() { issues.push(issue("invalid_evidence", &ctx, "empty evidence id".into())); } }
    }

    // State, controls, parameters.
    for s in &world.state.scalars {
        let ctx = format!("state.{}", s.name);
        if let Err(e) = Unit::parse(&s.unit) { issues.push(issue("invalid_unit", &ctx, e.to_string())); }
        if let Some(v) = s.initial {
            if !v.is_finite() { issues.push(issue("non_finite", &ctx, "initial not finite".into())); }
            if s.provenance == ProvenanceKind::Unknown { issues.push(issue("unknown_provenance_with_value", &ctx, "initial value present with Unknown provenance".into())); }
        }
        if let Some([lo, hi]) = s.bounds {
            if lo > hi { issues.push(issue("invalid_bounds", &ctx, "bounds min > max".into())); }
            if let Some(v) = s.initial { if v < lo || v > hi { issues.push(issue("out_of_bounds", &ctx, format!("initial {v} outside [{lo},{hi}]"))); } }
        }
    }
    for d in &world.state.discrete {
        let ctx = format!("discrete.{}", d.name);
        if !matches!(d.dtype.as_str(), "bool" | "int" | "text") { issues.push(issue("invalid_dtype", &ctx, format!("unknown dtype {}", d.dtype))); }
        if let Some(v) = &d.initial {
            let ok = matches!((d.dtype.as_str(), v), ("bool", DiscreteValue::Bool(_)) | ("int", DiscreteValue::Int(_)) | ("text", DiscreteValue::Text(_)));
            if !ok { issues.push(issue("discrete_type_mismatch", &ctx, "initial value kind does not match dtype".into())); }
        }
    }
    for c in &world.controls {
        let ctx = format!("control.{}", c.name);
        if let Err(e) = Unit::parse(&c.unit) { issues.push(issue("invalid_unit", &ctx, e.to_string())); }
        if let Some(v) = c.value {
            if !v.is_finite() { issues.push(issue("non_finite", &ctx, "value not finite".into())); }
            if c.provenance == ProvenanceKind::Unknown { issues.push(issue("unknown_provenance_with_value", &ctx, "value present with Unknown provenance".into())); }
            if let Some(lo) = c.min { if v < lo { issues.push(issue("out_of_bounds", &ctx, format!("value {v} < min {lo}"))); } }
            if let Some(hi) = c.max { if v > hi { issues.push(issue("out_of_bounds", &ctx, format!("value {v} > max {hi}"))); } }
        }
        if let (Some(lo), Some(hi)) = (c.min, c.max) { if lo > hi { issues.push(issue("invalid_bounds", &ctx, "min > max".into())); } }
    }
    for p in &world.parameters {
        let ctx = format!("parameter.{}", p.name);
        let q = Quantity { value: p.value, unit: p.unit.clone(), provenance: p.provenance, uncertainty: p.uncertainty.clone(), note: p.description.clone(), source: p.source.clone() };
        check_quantity(&q, &ctx, &mut issues);
        if let (Some(lo), Some(hi)) = (p.min, p.max) {
            if lo > hi { issues.push(issue("invalid_bounds", &ctx, "min > max".into())); }
            if let Some(v) = p.value { if v < lo || v > hi { issues.push(issue("out_of_bounds", &ctx, format!("value {v} outside [{lo},{hi}]"))); } }
        }
    }

    let methods = ["rk4", "semi_implicit", "verlet", "explicit_euler", "heun", "analytic", "backend"];
    if !methods.contains(&world.backend.method.as_str()) {
        issues.push(issue("unsupported_method", "backend", format!("unsupported numerical method `{}`", world.backend.method)));
    }

    // Mechanisms.
    let mut gravity_mechanisms = 0usize;
    for m in &world.mechanisms {
        let ctx = format!("mechanism:{}", m.id);
        if m.version.trim().is_empty() { issues.push(issue("missing_version", &ctx, "mechanism version is empty".into())); }
        if let Some(t) = &m.target {
            if t != "global" && world.entity(t).is_none() { issues.push(issue("unknown_target", &ctx, format!("target entity `{t}` does not exist"))); }
        }
        if let Some(method) = &m.method {
            if !methods.contains(&method.as_str()) { issues.push(issue("unsupported_method", &ctx, format!("unsupported method `{method}`"))); }
        }
        for sm in &m.supported_methods {
            if !methods.contains(&sm.as_str()) { issues.push(issue("unsupported_method", &ctx, format!("unsupported supported_methods entry `{sm}`"))); }
        }
        if world.backend.kind == "internal" && !m.supported_methods.is_empty() && !m.supported_methods.iter().any(|s| s == &world.backend.method) {
            if matches!(m.kind, MechanismKind::Ode | MechanismKind::Force | MechanismKind::Gravity) {
                issues.push(issue("method_not_supported", &ctx, format!("mechanism does not support backend method `{}`", world.backend.method)));
            }
        }
        for p in &m.parameters {
            let q = Quantity { value: p.value, unit: p.unit.clone(), provenance: p.provenance, uncertainty: p.uncertainty.clone(), note: p.description.clone(), source: p.source.clone() };
            check_quantity(&q, &format!("{ctx}.param.{}", p.name), &mut issues);
            if let (Some(lo), Some(hi)) = (p.min, p.max) {
                if lo > hi { issues.push(issue("invalid_bounds", &format!("{ctx}.param.{}", p.name), "min > max".into())); }
                if let Some(v) = p.value { if v < lo || v > hi { issues.push(issue("out_of_bounds", &format!("{ctx}.param.{}", p.name), format!("value {v} outside [{lo},{hi}]"))); } }
            }
        }
        for inp in &m.inputs {
            if !matches!(inp.value_type.as_str(), "scalar" | "vec3" | "bool") {
                issues.push(issue("invalid_var_type", &ctx, format!("input {} has unknown type {}", inp.name, inp.value_type)));
            }
            if let Err(e) = Unit::parse(&inp.unit) { issues.push(issue("invalid_unit", &ctx, format!("input {}: {e}", inp.name))); }
            if let Some(src) = m.bindings.get(&inp.name) {
                let known_src = world.state.scalars.iter().any(|s| &s.name == src)
                    || world.controls.iter().any(|c| &c.name == src)
                    || world.parameters.iter().any(|p| &p.name == src)
                    || world.state.discrete.iter().any(|d| &d.name == src)
                    || matches!(src.as_str(), "pos" | "vel" | "mass" | "time" | "force" | "acc");
                if !known_src { issues.push(issue("unknown_binding", &ctx, format!("input {} bound to unknown source `{src}`", inp.name))); }
            }
        }
        let env = world_type_env(world, Some(m));
        if let Some(cond) = &m.applicability.condition {
            check_expr(cond, &env, Some(Type::Bool), &format!("{ctx}.applicability"), &mut issues);
        }
        match m.kind {
            MechanismKind::Ode => {
                if m.derivatives.is_empty() { issues.push(issue("missing_derivatives", &ctx, "ode mechanism has no derivatives".into())); }
                for (target, expr_src) in &m.derivatives {
                    // Target may be a local input bound to a state scalar or a direct world scalar.
                    let source_name = m.bindings.get(target).cloned().unwrap_or_else(|| target.clone());
                    let Some(state) = world.state.scalars.iter().find(|s| s.name == source_name) else {
                        issues.push(issue("unknown_derivative_target", &ctx, format!("derivative target `{target}` (bound to `{source_name}`) is not a world scalar state variable")));
                        continue;
                    };
                    let Ok(u) = Unit::parse(&state.unit) else { continue };
                    check_expr(expr_src, &env, Some(Type::Scalar(u.dim.sub(Dimension::T))), &format!("{ctx}.d({target})/dt"), &mut issues);
                }
            }
            MechanismKind::Force | MechanismKind::Gravity => {
                let Some(target) = &m.target else {
                    issues.push(issue("missing_target", &ctx, "force mechanism has no target entity".into()));
                    continue;
                };
                if target == "global" { issues.push(issue("missing_target", &ctx, "force mechanism requires an entity target".into())); }
                let Some(expr_src) = &m.force else {
                    issues.push(issue("missing_force", &ctx, "force mechanism has no force expression".into()));
                    continue;
                };
                check_expr(expr_src, &env, Some(Type::Vec3(Dimension::FORCE)), &format!("{ctx}.force"), &mut issues);
                if m.kind == MechanismKind::Gravity || m.family == "gravity" {
                    gravity_mechanisms += 1;
                    if world.backend.owns_gravity && !m.backend_owned && m.enabled {
                        issues.push(issue("double_gravity", &ctx, "gravity is owned by the backend and also applied by a non-backend-owned gravity mechanism".into()));
                    }
                }
            }
            MechanismKind::Algebraic => {
                if m.expression.is_some() && m.equations.is_empty() {
                    issues.push(warning("algebraic_no_target", &ctx, "algebraic mechanism has expression but no equations/target binding".into()));
                }
                for (target, expr_src) in &m.equations {
                    let Some(state) = world.state.scalars.iter().find(|s| &s.name == target) else {
                        issues.push(issue("unknown_equation_target", &ctx, format!("algebraic target `{target}` is not a world scalar")));
                        continue;
                    };
                    if let Ok(u) = Unit::parse(&state.unit) {
                        check_expr(expr_src, &env, Some(Type::Scalar(u.dim)), &format!("{ctx}.equation[{target}]"), &mut issues);
                    }
                }
            }
            MechanismKind::DiscreteUpdate => {
                if m.equations.is_empty() { issues.push(issue("missing_equations", &ctx, "discrete_update has no equations".into())); }
                for (target, expr_src) in &m.equations {
                    if let Some(d) = world.state.discrete.iter().find(|d| &d.name == target) {
                        let expected = if d.dtype == "bool" { Some(Type::Bool) } else { None };
                        check_expr(expr_src, &env, expected, &format!("{ctx}.equation[{target}]"), &mut issues);
                    } else if let Some(s) = world.state.scalars.iter().find(|s| &s.name == target) {
                        if let Ok(u) = Unit::parse(&s.unit) { check_expr(expr_src, &env, Some(Type::Scalar(u.dim)), &format!("{ctx}.equation[{target}]"), &mut issues); }
                    } else {
                        issues.push(issue("unknown_equation_target", &ctx, format!("unknown discrete/scalar target `{target}`")));
                    }
                }
            }
            MechanismKind::Event => {
                let Some(guard) = &m.guard else { issues.push(issue("missing_guard", &ctx, "event mechanism has no guard".into())); continue; };
                check_expr(guard, &env, Some(Type::Bool), &format!("{ctx}.guard"), &mut issues);
                if m.effects.is_empty() { issues.push(issue("missing_effects", &ctx, "event mechanism has no effects".into())); }
                for eff in &m.effects {
                    if let Some(s) = world.state.scalars.iter().find(|s| &s.name == &eff.target) {
                        if let Ok(u) = Unit::parse(&s.unit) {
                            check_expr(&eff.expr, &env, Some(Type::Scalar(u.dim)), &format!("{ctx}.effect[{}]", eff.target), &mut issues);
                        }
                    } else if let Some(d) = world.state.discrete.iter().find(|d| &d.name == &eff.target) {
                        let expected = if d.dtype == "bool" { Some(Type::Bool) } else { None };
                        check_expr(&eff.expr, &env, expected, &format!("{ctx}.effect[{}]", eff.target), &mut issues);
                    } else {
                        issues.push(issue("unknown_effect_target", &ctx, format!("effect target `{}` does not exist", eff.target)));
                    }
                    if !matches!(eff.mode.as_str(), "assign" | "add") {
                        issues.push(issue("invalid_effect_mode", &ctx, format!("unknown effect mode `{}`", eff.mode)));
                    }
                }
            }
        }
        if let Some(cert) = &m.validation_scope.certificate {
            let fp = mechanism_fingerprint(m);
            if cert.mechanism_id != m.id || cert.mechanism_version != m.version || cert.mechanism_fingerprint != fp {
                let msg = format!("certificate {} does not match mechanism id/version/fingerprint ({})", cert.id, fp);
                if allow_stale_certificates {
                    issues.push(warning("stale_certificate", &ctx, msg));
                } else {
                    issues.push(issue("stale_certificate", &ctx, msg));
                }
            }
        }
        for ev in &m.evidence { if ev.id.is_empty() { issues.push(issue("invalid_evidence", &ctx, "empty evidence id".into())); } }
        if m.limitations.is_empty() {
            issues.push(warning("no_limitations_declared", &ctx, "mechanism declares no limitations".into()));
        }
        if m.validation_scope.validated_against.is_empty() && m.provenance == ProvenanceKind::Learned {
            issues.push(warning("unvalidated_learned_mechanism", &ctx, "learned mechanism has no declared validation scope".into()));
        }
    }
    if gravity_mechanisms > 1 && world.backend.kind == "internal" {
        issues.push(warning("multiple_gravity", "mechanisms", format!("{gravity_mechanisms} gravity mechanisms declared; ensure targets do not overlap")));
    }

    // Joints.
    let mut seen_joint = HashSet::new();
    for j in &world.joints {
        let ctx = format!("joint:{}", j.id);
        if !seen_joint.insert(j.id.clone()) { issues.push(issue("duplicate_id", &ctx, "duplicate joint id".into())); }
        if !matches!(j.kind.as_str(), "fixed" | "revolute" | "spherical" | "prismatic") {
            issues.push(issue("invalid_joint_kind", &ctx, format!("unsupported joint kind `{}`", j.kind)));
        }
        for id in [&j.entity_a, &j.entity_b] {
            if world.entity(id).is_none() { issues.push(issue("unknown_entity", &ctx, format!("entity `{id}` does not exist"))); }
        }
        if j.entity_a == j.entity_b { issues.push(issue("invalid_joint", &ctx, "joint connects an entity to itself".into())); }
        for a in [j.anchor_a, j.anchor_b] {
            if a.iter().any(|v| !v.is_finite()) { issues.push(issue("non_finite", &ctx, "joint anchor not finite".into())); }
        }
        if j.axis.iter().any(|v| !v.is_finite()) || Vec3::from_array(j.axis).norm() < 1e-12 {
            issues.push(issue("invalid_joint_axis", &ctx, "joint axis must be finite and non-zero".into()));
        }
        if let Some(lim) = j.limits {
            if lim[0] > lim[1] { issues.push(issue("invalid_limits", &ctx, "joint limits min > max".into())); }
        }
        if let Some(m) = &j.motor {
            if !m.target_velocity.is_finite() || !m.factor.is_finite() || m.factor <= 0.0 {
                issues.push(issue("invalid_motor", &ctx, "motor target_velocity finite and factor > 0 required".into()));
            }
        }
    }

    // Constraints.
    for c in &world.constraints {
        let ctx = format!("constraint:{}", c.id);
        if c.tolerance <= 0.0 || !c.tolerance.is_finite() { issues.push(issue("invalid_tolerance", &ctx, "tolerance must be > 0".into())); }
        match c.kind {
            ConstraintKind::JointDistance => {
                if c.entity_a.is_none() || c.entity_b.is_none() { issues.push(issue("missing_entities", &ctx, "joint distance requires entity_a and entity_b".into())); }
                for id in [&c.entity_a, &c.entity_b].into_iter().flatten() {
                    if world.entity(id).is_none() { issues.push(issue("unknown_entity", &ctx, format!("entity `{id}` does not exist"))); }
                }
                match &c.distance {
                    Some(d) => {
                        check_quantity(d, &format!("{ctx}.distance"), &mut issues);
                        if let Some(v) = d.value { if v < 0.0 { issues.push(issue("invalid_distance", &ctx, "negative distance".into())); } }
                        if let Ok(u) = Unit::parse(&d.unit) { if u.dim != Dimension::L { issues.push(issue("distance_unit", &ctx, "distance must have length dimension".into())); } }
                    }
                    None => issues.push(issue("missing_distance", &ctx, "joint distance is unknown".into())),
                }
            }
            ConstraintKind::Custom => {
                let Some(src) = &c.expr else { issues.push(issue("missing_expr", &ctx, "custom constraint has no expression".into())); continue; };
                let env = world_type_env(world, None);
                check_expr(src, &env, Some(Type::Bool), &ctx, &mut issues);
            }
            ConstraintKind::NonPenetration => {
                if c.entity_a.is_none() || c.entity_b.is_none() { issues.push(issue("missing_entities", &ctx, "nonpenetration constraint requires entities".into())); }
            }
            ConstraintKind::Relationship => {}
        }
    }

    // Invariants.
    for inv in &world.invariants {
        let ctx = format!("invariant:{}", inv.id);
        let env = world_type_env(world, None);
        if inv.tolerance < 0.0 || inv.relative_tolerance < 0.0 { issues.push(issue("invalid_tolerance", &ctx, "negative tolerance".into())); }
        let expected = match inv.kind.as_str() {
            "energy" => Some(Type::Scalar(Dimension::ENERGY)),
            "momentum" => Some(Type::Scalar(Dimension::MOMENTUM)),
            "mass" => Some(Type::Scalar(Dimension::M)),
            _ => None,
        };
        if let Some(src) = &inv.expression {
            check_expr(src, &env, expected, &format!("{ctx}.expression"), &mut issues);
        } else { issues.push(issue("missing_expression", &ctx, "invariant has no expression".into())); }
        if let Some(src) = &inv.dissipation {
            check_expr(src, &env, Some(Type::Scalar(Dimension::POWER)), &format!("{ctx}.dissipation"), &mut issues);
        }
        if let Some(src) = &inv.external_power {
            check_expr(src, &env, Some(Type::Scalar(Dimension::POWER)), &format!("{ctx}.external_power"), &mut issues);
        }
        if inv.kind == "energy" && !inv.isolated && inv.dissipation.is_none() && inv.external_power.is_none() {
            issues.push(warning("unqualified_energy_invariant", &ctx, "energy invariant is neither isolated nor has dissipation/external power".into()));
        }
    }

    // Relationships.
    let known_relations = ["above", "below", "inside", "outside", "near", "far", "on_top_of", "attached_to", "intersecting", "facing", "between"];
    for r in &world.relationships {
        let ctx = format!("relationship:{}", r.id);
        if !known_relations.contains(&r.relation.as_str()) {
            issues.push(issue("unknown_relation", &ctx, format!("unsupported relation `{}`", r.relation)));
        }
        if !matches!(r.mode.as_str(), "exact" | "region" | "sampled" | "constraint") {
            issues.push(issue("invalid_relation_mode", &ctx, format!("unknown mode `{}`", r.mode)));
        }
        let expected_arity = if r.relation == "between" { 3 } else { 2 };
        if r.entities.len() != expected_arity {
            issues.push(issue("relation_arity", &ctx, format!("`{}` expects {} entities, got {}", r.relation, expected_arity, r.entities.len())));
        }
        for id in &r.entities {
            if world.entity(id).is_none() { issues.push(issue("unknown_entity", &ctx, format!("entity `{id}` does not exist"))); }
        }
        if let Some(q) = &r.clearance { check_quantity(q, &format!("{ctx}.clearance"), &mut issues); }
        if let Some(q) = &r.threshold { check_quantity(q, &format!("{ctx}.threshold"), &mut issues); }
        if matches!(r.relation.as_str(), "near" | "far") && r.threshold.as_ref().and_then(|q| q.value).is_none() {
            issues.push(issue("missing_threshold", &ctx, "near/far relationship requires a known threshold".into()));
        }
    }

    // Actions.
    for a in &world.actions {
        let ctx = format!("action:{}", a.id);
        if let Err(e) = Unit::parse(&a.unit) { issues.push(issue("invalid_unit", &ctx, e.to_string())); }
        if let (Some(lo), Some(hi)) = (a.min, a.max) { if lo > hi { issues.push(issue("invalid_bounds", &ctx, "min > max".into())); } }
        match a.kind {
            ActionKind::SetScalar => {
                let Some(t) = &a.target else { issues.push(issue("missing_target", &ctx, "set_scalar requires target".into())); continue; };
                match world.state.scalars.iter().find(|s| &s.name == t) {
                    Some(s) => {
                        let d_target = unit_dim(&s.unit).ok();
                        let d_action = unit_dim(&a.unit).ok();
                        if let (Some(x), Some(y)) = (d_target, d_action) { if x != y { issues.push(issue("action_unit_mismatch", &ctx, format!("target {} has unit {} but action unit is {}", t, s.unit, a.unit))); } }
                    }
                    None => issues.push(issue("unknown_target", &ctx, format!("scalar state `{t}` does not exist"))),
                }
            }
            ActionKind::SetControl => {
                let Some(t) = &a.target else { issues.push(issue("missing_target", &ctx, "set_control requires target".into())); continue; };
                match world.controls.iter().find(|c| &c.name == t) {
                    Some(c) => {
                        let d_target = unit_dim(&c.unit).ok();
                        let d_action = unit_dim(&a.unit).ok();
                        if let (Some(x), Some(y)) = (d_target, d_action) { if x != y { issues.push(issue("action_unit_mismatch", &ctx, format!("control {} unit {} vs action unit {}", t, c.unit, a.unit))); } }
                    }
                    None => issues.push(issue("unknown_target", &ctx, format!("control `{t}` does not exist"))),
                }
            }
            ActionKind::SetDiscrete => {
                let Some(t) = &a.target else { issues.push(issue("missing_target", &ctx, "set_discrete requires target".into())); continue; };
                if !world.state.discrete.iter().any(|d| &d.name == t) { issues.push(issue("unknown_target", &ctx, format!("discrete state `{t}` does not exist"))); }
            }
            ActionKind::ApplyImpulse | ActionKind::SetVelocity | ActionKind::SetForce => {
                let Some(t) = &a.target else { issues.push(issue("missing_target", &ctx, "action requires target entity".into())); continue; };
                if world.entity(t).is_none() { issues.push(issue("unknown_target", &ctx, format!("entity `{t}` does not exist"))); }
                else {
                    let expected_dim = match a.kind {
                        ActionKind::ApplyImpulse => Dimension::MOMENTUM,
                        ActionKind::SetVelocity => Dimension::VELOCITY,
                        ActionKind::SetForce => Dimension::FORCE,
                        _ => Dimension::NONE,
                    };
                    if let Some(d) = unit_dim(&a.unit).ok() { if d != expected_dim { issues.push(issue("action_unit_mismatch", &ctx, format!("action unit `{}` has wrong dimension for {:?}", a.unit, a.kind))); } }
                    if let Some(comp) = &a.component { if !matches!(comp.as_str(), "x" | "y" | "z") { issues.push(issue("invalid_component", &ctx, format!("unknown component `{comp}`"))); } }
                }
            }
            ActionKind::Noop => {}
        }
    }

    // Reward and termination expressions (optional; part of the agent interface).
    let base_env = world_type_env(world, None);
    if let Some(src) = &world.reward {
        if let Ok((_, ty)) = crate::expr::Expr::compile(src, &base_env) {
            match ty { crate::expr::Type::Scalar(_) => {}, _ => issues.push(issue("reward_type", "world.reward", "reward must be numeric".into())) }
        } else if let Err(e) = crate::expr::Expr::compile(src, &base_env) {
            issues.push(issue("expression_error", "world.reward", e.to_string()));
        }
    }
    if let Some(src) = &world.termination {
        if let Err(e) = crate::expr::Expr::compile(src, &base_env) {
            issues.push(issue("expression_error", "world.termination", e.to_string()));
        } else if let Ok((_, ty)) = crate::expr::Expr::compile(src, &base_env) {
            if ty != Type::Bool { issues.push(issue("termination_type", "world.termination", "termination must be bool".into())); }
        }
    }

    // Observations.
    for obs in &world.observations {
        let ctx = format!("observation:{}", obs.id);
        if let Some(t) = &obs.target {
            let known = world.entity(t).is_some() || world.state.scalars.iter().any(|s| &s.name == t) || world.controls.iter().any(|c| &c.name == t) || world.state.discrete.iter().any(|d| &d.name == t);
            if !known { issues.push(issue("unknown_target", &ctx, format!("observation target `{t}` does not exist"))); }
        }
        if let Err(e) = Unit::parse(&obs.unit) { issues.push(issue("invalid_unit", &ctx, e.to_string())); }
    }

    Ok(issues)
}

pub fn require_valid(world: &World) -> Result<()> {
    let issues = validate_world(world, false)?;
    let errors: Vec<_> = issues.iter().filter(|i| i.severity == Severity::Error).collect();
    if errors.is_empty() { Ok(()) } else {
        Err(SpatialError::Validation(errors.iter().map(|e| e.to_string()).collect::<Vec<_>>().join("; ")))
    }
}

/// Report missing information without inventing values.
pub fn missing_information(world: &World) -> Vec<String> {
    let mut out = Vec::new();
    for e in &world.entities {
        let name = &e.id;
        if !matches!(e.kind, EntityKind::Frame | EntityKind::Abstract | EntityKind::Region) {
            match &e.mass {
                None => out.push(format!("{name}: mass unknown (property absent)")),
                Some(m) if m.value.is_none() => out.push(format!("{name}: mass unknown")),
                _ => {}
            }
            if e.geometry.is_none() { out.push(format!("{name}: geometry unknown")); }
            if e.inertia.as_ref().and_then(|i| i.tensor).is_none() { out.push(format!("{name}: inertia tensor unknown (may be computed only if geometry+mass+density declared)")); }
            let collision = e.collision.as_ref();
            let friction = collision.and_then(|c| c.friction.as_ref()).and_then(|q| q.value);
            if friction.is_none() { out.push(format!("{name}: collision friction unknown")); }
            let restitution = collision.and_then(|c| c.restitution.as_ref()).and_then(|q| q.value);
            if restitution.is_none() { out.push(format!("{name}: restitution unknown")); }
        }
        if e.linear_velocity.as_ref().and_then(|v| v.value).is_none() && matches!(e.kind, EntityKind::RigidBody | EntityKind::Kinematic) {
            out.push(format!("{name}: initial linear velocity unknown"));
        }
        if e.angular_velocity.as_ref().and_then(|v| v.value).is_none() && e.kind == EntityKind::RigidBody {
            out.push(format!("{name}: initial angular velocity unknown"));
        }
    }
    for s in &world.state.scalars {
        if s.initial.is_none() { out.push(format!("state.{}: initial value unknown", s.name)); }
    }
    for c in &world.controls {
        if c.value.is_none() { out.push(format!("control.{}: initial value unknown", c.name)); }
    }
    for p in &world.parameters {
        if p.value.is_none() { out.push(format!("parameter.{}: value unknown", p.name)); }
    }
    for c in &world.constraints {
        if c.kind == ConstraintKind::JointDistance && c.distance.as_ref().and_then(|d| d.value).is_none() {
            out.push(format!("constraint.{}: joint distance unknown", c.id));
        }
    }
    for m in &world.mechanisms {
        for p in &m.parameters {
            if p.value.is_none() { out.push(format!("mechanism.{}.parameter.{}: value unknown", m.id, p.name)); }
        }
        for l in &m.limitations { out.push(format!("mechanism.{}: limitation: {}", m.id, l)); }
    }
    out
}

/// Build a map from mechanism local output binding to world target.
pub fn resolve_binding(m: &Mechanism, local: &str) -> String {
    m.bindings.get(local).cloned().unwrap_or_else(|| local.to_string())
}

/// Summary of type information for debugging / spec reports.
pub fn type_summary(world: &World) -> BTreeMap<String, String> {
    let env = world_type_env(world, None);
    env.into_iter().map(|(k, v)| (k, v.describe())).collect()
}
