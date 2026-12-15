//! Rapier 3D backend for Spatial IR.
//!
//! Ownership contract:
//! - Spatial IR owns entity definitions, geometry, material parameters, actions,
//!   mechanisms and validation scope.
//! - Rapier owns rigid-body translational/rotational state, contact generation,
//!   impulse solving and joint constraints. Scalar ODE integration is owned by the
//!   core backend, never both.
//! - Gravity is applied exactly once: either by Rapier (`backend.owns_gravity=true`)
//!   or by an explicit force mechanism. Validation rejects double gravity.

use rapier3d::prelude::*;
use serde::{Deserialize, Serialize};
use spatial_ir::agent::{ActionRequest, ConstraintCheck, ConstraintReport, Explanations, Observation, Snapshot, StepOutcome, UncertaintyReport};
use spatial_ir::error::{Result, SpatialError};
use spatial_ir::expr::{EvalEnv, Expr, Value};
use spatial_ir::geom::{CompoundChild, Shape, Transform, Vec3};
use spatial_ir::integrate::apply_parameter_overrides;
use spatial_ir::model::*;
use spatial_ir::relationships::evaluate_relationship;
use spatial_ir::units::Unit;
use spatial_ir::{require_valid, missing_information};
use std::collections::{BTreeMap, HashMap};
use std::sync::Arc;

fn real(v: f64, ctx: &str) -> Result<f32> {
    if !v.is_finite() { return Err(SpatialError::NonFinite(ctx.into())); }
    Ok(v as f32)
}
fn vec3(v: [f64; 3], ctx: &str) -> Result<Vector> {
    Ok(Vector::new(real(v[0], ctx)?, real(v[1], ctx)?, real(v[2], ctx)?))
}
fn quat_from_sf(q: [f64; 4]) -> Rotation {
    // Spatial IR quaternion is scalar-first (w,x,y,z); glam expects (x,y,z,w).
    Rotation::from_xyzw(q[1] as f32, q[2] as f32, q[3] as f32, q[0] as f32).normalize()
}

#[derive(Debug, Clone)]
struct CompiledForceMech {
    id: String,
    target: String,
    expr: Expr,
    applicability: Option<Expr>,
    params: Vec<(String, Option<f64>, f64)>,
    bindings: BTreeMap<String, String>,
    priority: i32,
}

struct RapierModel {
    world: Arc<World>,
    body_map: BTreeMap<String, RigidBodyHandle>,
    body_mass: BTreeMap<String, f64>,
    collider_ids: BTreeMap<String, Vec<ColliderHandle>>,
    forces: Vec<CompiledForceMech>,
    discrete_updates: Vec<(String, i32, Vec<(String, Expr)>)>,
    dt: f64,
    substeps: usize,
    owns_gravity: bool,
    fingerprint: String,
}

#[derive(Serialize, Deserialize)]
struct RapierState {
    pw: PhysicsWorld,
    time: f64,
    controls: BTreeMap<String, f64>,
    discrete: BTreeMap<String, DiscreteValue>,
    extra_force: BTreeMap<String, [f64; 3]>,
    rng: u64,
    step_count: u64,
    event_log: Vec<(f64, String)>,
    #[serde(default)]
    model_fingerprint: String,
}

/// Rapier backend handle. Cheap enough to snapshot via bincode; immutable model is shared.
pub struct RapierBackend {
    model: Arc<RapierModel>,
    state: RapierState,
    last_explain: Explanations,
}

impl RapierBackend {
    pub fn from_world(world: World, options: &spatial_ir::SimOptions) -> Result<RapierBackend> {
        let world = apply_parameter_overrides(&world, &options.parameter_overrides)?;
        require_valid(&world)?;
        if world.backend.kind != "rapier" {
            return Err(SpatialError::Backend(format!("RapierBackend requires backend.kind=rapier, got `{}`", world.backend.kind)));
        }
        if world.backend.precision != "f32" {
            return Err(SpatialError::Unsupported(format!("rapier3d 0.36 feature set compiled here is f32; requested precision `{}` is unsupported (f64 not available in this pinned build)", world.backend.precision)));
        }
        if world.backend.owns_gravity && world.backend.gravity.iter().all(|v| *v == 0.0) {
            // Zero gravity with owns_gravity=true is an explicit zero-gravity scenario.
        }
        // Backend ownership restrictions.
        if !world.state.scalars.is_empty() {
            return Err(SpatialError::Unsupported("rapier backend does not integrate scalar state variables; use the internal core for scalar ODE worlds".into()));
        }
        for m in &world.mechanisms {
            if !m.enabled { continue; }
            match m.kind {
                MechanismKind::Ode => return Err(SpatialError::Unsupported(format!("mechanism {}: ODE mechanisms are owned by the internal core backend, not Rapier", m.id))),
                MechanismKind::Event => return Err(SpatialError::Unsupported(format!("mechanism {}: event mechanisms are not executed by the Rapier backend prototype", m.id))),
                MechanismKind::Algebraic => return Err(SpatialError::Unsupported(format!("mechanism {}: algebraic mechanisms are not executed by the Rapier backend prototype", m.id))),
                _ => {}
            }
        }

        let frame_transforms = resolve_frames(&world)?;
        let mut pw = PhysicsWorld::new();
        pw.gravity = if world.backend.owns_gravity { vec3(world.backend.gravity, "gravity")? } else { Vector::ZERO };
        pw.integration_parameters.dt = real(world.backend.dt, "dt")?;
        pw.integration_parameters.num_solver_iterations = world.backend.solver_iterations.max(1);
        let mut body_map = BTreeMap::new();
        let mut body_mass = BTreeMap::new();
        let mut collider_ids: BTreeMap<String, Vec<ColliderHandle>> = BTreeMap::new();

        for e in &world.entities {
            if !matches!(e.kind, EntityKind::RigidBody | EntityKind::Static | EntityKind::Kinematic) { continue; }
            // World pose.
            let local = e.transform;
            let world_t = match &e.parent { Some(p) => frame_transforms.get(p).ok_or_else(|| SpatialError::Validation(format!("entity {}: parent frame {p} missing", e.id)))?.compose(&local), None => local };
            let scale = world_t.scale;
            if (scale[0] - scale[1]).abs() > 1e-9 || (scale[1] - scale[2]).abs() > 1e-9 || scale.iter().any(|s| *s <= 0.0) {
                return Err(SpatialError::Unsupported(format!("entity {}: non-uniform/negative transform scale {:?} is unsupported", e.id, scale)));
            }
            let uniform_scale = scale[0];
            let pos = if let Some(pq) = &e.position {
                if let Some(v) = pq.value {
                    let u = Unit::parse(&pq.unit)?;
                    if u.dim != spatial_ir::units::Dimension::L { return Err(SpatialError::Validation(format!("entity {}: position unit must be length", e.id))); }
                    [v[0] * u.scale, v[1] * u.scale, v[2] * u.scale]
                } else { return Err(SpatialError::UnknownState(format!("entity {}: position unknown", e.id))); }
            } else { world_t.translation };
            let rot = if let Some(oq) = &e.orientation {
                let q = oq.value.ok_or_else(|| SpatialError::UnknownState(format!("entity {}: orientation unknown", e.id)))?;
                { let n = spatial_ir::geom::Quat::new(q[0], q[1], q[2], q[3]).normalize()?; [n.w, n.x, n.y, n.z] }
            } else { world_t.rotation };
            let pose = Pose::from_parts(vec3(pos, "position")?, quat_from_sf(rot));

            let mut builder = match e.kind {
                EntityKind::RigidBody => RigidBodyBuilder::dynamic(),
                EntityKind::Static => RigidBodyBuilder::fixed(),
                EntityKind::Kinematic => RigidBodyBuilder::kinematic_velocity_based(),
                _ => unreachable!(),
            };
            builder = builder.pose(pose);
            if matches!(e.kind, EntityKind::RigidBody | EntityKind::Kinematic) {
                let lv = e.linear_velocity.as_ref().and_then(|q| q.value).ok_or_else(|| SpatialError::UnknownState(format!("entity {}: initial linear velocity unknown; supply explicit [0,0,0] if at rest", e.id)))?;
                let lv_u = Unit::parse(&e.linear_velocity.as_ref().unwrap().unit)?;
                if lv_u.dim != spatial_ir::units::Dimension::VELOCITY { return Err(SpatialError::Validation(format!("entity {}: velocity unit must be m/s", e.id))); }
                let av = e.angular_velocity.as_ref().and_then(|q| q.value).ok_or_else(|| SpatialError::UnknownState(format!("entity {}: initial angular velocity unknown; supply explicit [0,0,0] if not rotating", e.id)))?;
                let av_u = Unit::parse(&e.angular_velocity.as_ref().unwrap().unit)?;
                if av_u.dim != spatial_ir::units::Dimension::ANGULAR_VELOCITY { return Err(SpatialError::Validation(format!("entity {}: angular velocity unit must be rad/s", e.id))); }
                builder = builder.linvel(vec3([lv[0] * lv_u.scale, lv[1] * lv_u.scale, lv[2] * lv_u.scale], "linvel")?)
                    .angvel(vec3([av[0] * av_u.scale, av[1] * av_u.scale, av[2] * av_u.scale], "angvel")?);
            }
            let mut body_mprops: Option<MassProperties> = None;
            if e.kind == EntityKind::RigidBody {
                let mass_q = e.mass.as_ref().ok_or_else(|| SpatialError::UnknownState(format!("entity {}: mass unknown for dynamic body", e.id)))?;
                let mass_val = mass_q.value.ok_or_else(|| SpatialError::UnknownState(format!("entity {}: mass unknown", e.id)))?;
                let mass = mass_val * Unit::parse(&mass_q.unit)?.scale;
                if !(mass > 0.0) { return Err(SpatialError::Validation(format!("entity {}: mass must be > 0", e.id))); }
                let com = e.center_of_mass.ok_or_else(|| SpatialError::UnknownState(format!("entity {}: center of mass unknown", e.id)))?;
                let inertia = e.inertia.as_ref().and_then(|i| i.tensor).ok_or_else(|| SpatialError::UnknownState(format!("entity {}: inertia tensor unknown; supply an explicit tensor or derived tensor", e.id)))?;
                let iu = Unit::parse(&e.inertia.as_ref().unwrap().unit)?;
                let mut cols = [[0.0f32; 3]; 3];
                for r in 0..3 { for c in 0..3 { cols[c][r] = real(inertia[r][c] * iu.scale, "inertia")?; } }
                let mat = Matrix::from_cols_array_2d(&cols);
                let mprops = MassProperties::with_inertia_matrix(vec3(com, "center_of_mass")?, real(mass, "mass")?, mat);
                builder = builder.additional_mass_properties(mprops);
                body_mprops = Some(mprops);
                body_mass.insert(e.id.clone(), mass);
            }
            let body = pw.insert_body(builder);
            if let Some(mp) = body_mprops {
                if let Some(b) = pw.bodies.get_mut(body) { b.set_additional_mass_properties(mp, true); }
            }
            body_map.insert(e.id.clone(), body);

            // Colliders for entities that declare collision enabled.
            let collision_enabled = e.collision.as_ref().map(|c| c.enabled).unwrap_or(false);
            if collision_enabled {
                let shape = e.geometry.as_ref().ok_or_else(|| SpatialError::UnknownState(format!("entity {}: collision enabled but geometry unknown", e.id)))?;
                let friction_q = e.collision.as_ref().and_then(|c| c.friction.as_ref()).or_else(|| e.material.as_ref().and_then(|m| m.friction.as_ref()));
                let restitution_q = e.collision.as_ref().and_then(|c| c.restitution.as_ref()).or_else(|| e.material.as_ref().and_then(|m| m.restitution.as_ref()));
                let friction = friction_q.and_then(|q| q.value).ok_or_else(|| SpatialError::UnknownState(format!("entity {}: collision friction unknown (do not invent defaults)", e.id)))?;
                let restitution = restitution_q.and_then(|q| q.value).ok_or_else(|| SpatialError::UnknownState(format!("entity {}: collision restitution unknown (do not invent defaults)", e.id)))?;
                let sensor = e.collision.as_ref().map(|c| c.sensor).unwrap_or(false);
                let mut builders = Vec::new();
                flatten_colliders(shape, Transform::identity(), uniform_scale, friction as f32, restitution as f32, sensor, &mut builders)?;
                let mut handles = Vec::new();
                for b in builders {
                    let h = pw.insert_collider(b, Some(body));
                    handles.push(h);
                }
                collider_ids.insert(e.id.clone(), handles);
            }
        }

        // Joints.
        // Ensure mass properties are effective before the first user action/step
        // (Rapier otherwise defers the recomputation to the first physics step).
        {
            let handles: Vec<RigidBodyHandle> = body_map.values().copied().collect();
            let colliders = &pw.colliders;
            for h in handles {
                if let Some(b) = pw.bodies.get_mut(h) {
                    b.recompute_mass_properties_from_colliders(colliders);
                }
            }
        }
        for j in &world.joints {
            let a = *body_map.get(&j.entity_a).ok_or_else(|| SpatialError::Validation(format!("joint {}: entity {} has no rapier body", j.id, j.entity_a)))?;
            let b = *body_map.get(&j.entity_b).ok_or_else(|| SpatialError::Validation(format!("joint {}: entity {} has no rapier body", j.id, j.entity_b)))?;
            let aa = vec3(j.anchor_a, "anchor_a")?;
            let ab = vec3(j.anchor_b, "anchor_b")?;
            let axis = vec3(j.axis, "axis")?.normalize();
            let contacts = j.contacts_enabled;
            let joint: GenericJoint = match j.kind.as_str() {
                "fixed" => FixedJointBuilder::new().local_anchor1(aa).local_anchor2(ab).contacts_enabled(contacts).build().into(),
                "revolute" => {
                    let mut bld = RevoluteJointBuilder::new(axis).local_anchor1(aa).local_anchor2(ab).contacts_enabled(contacts);
                    if let Some(lim) = j.limits { bld = bld.limits([lim[0] as f32, lim[1] as f32]); }
                    if let Some(m) = &j.motor {
                        if let Some(tp) = m.target_position {
                            bld = bld.motor_position(tp as f32, m.stiffness.unwrap_or(0.0) as f32, m.damping.unwrap_or(0.0) as f32);
                        } else {
                            bld = bld.motor_velocity(m.target_velocity as f32, m.factor as f32);
                        }
                        if let Some(mf) = m.max_force { bld = bld.motor_max_force(mf as f32); }
                    }
                    bld.build().into()
                }
                "prismatic" => {
                    let mut bld = PrismaticJointBuilder::new(axis).local_anchor1(aa).local_anchor2(ab).contacts_enabled(contacts);
                    if let Some(lim) = j.limits { bld = bld.limits([lim[0] as f32, lim[1] as f32]); }
                    if let Some(m) = &j.motor {
                        if let Some(tp) = m.target_position {
                            bld = bld.motor_position(tp as f32, m.stiffness.unwrap_or(0.0) as f32, m.damping.unwrap_or(0.0) as f32);
                        } else {
                            bld = bld.motor_velocity(m.target_velocity as f32, m.factor as f32);
                        }
                        if let Some(mf) = m.max_force { bld = bld.motor_max_force(mf as f32); }
                    }
                    bld.build().into()
                }
                "spherical" => {
                    let mut bld = SphericalJointBuilder::new().local_anchor1(aa).local_anchor2(ab).contacts_enabled(contacts);
                    if let Some(m) = &j.motor {
                        if let Some(tp) = m.target_position {
                            bld = bld.motor_position(JointAxis::AngX, tp as f32, m.stiffness.unwrap_or(0.0) as f32, m.damping.unwrap_or(0.0) as f32);
                        }
                        if let Some(mf) = m.max_force { bld = bld.motor_max_force(JointAxis::AngX, mf as f32); }
                    }
                    bld.build().into()
                }
                other => return Err(SpatialError::Unsupported(format!("joint {}: unsupported kind `{other}`", j.id))),
            };
            pw.insert_impulse_joint(a, b, joint);
        }

        // Force mechanisms.
        let mut forces = Vec::new();
        let mut discrete_updates: Vec<(String, i32, Vec<(String, Expr)>)> = Vec::new();
        for m in &world.mechanisms {
            if !m.enabled || m.backend_owned { continue; }
            if matches!(m.kind, MechanismKind::Force | MechanismKind::Gravity) {
                let target = m.target.clone().ok_or_else(|| SpatialError::Validation(format!("mechanism {} missing target", m.id)))?;
                if !body_map.contains_key(&target) { return Err(SpatialError::Validation(format!("mechanism {}: target {} has no rapier body", m.id, target))); }
                let expr = Expr::parse(m.force.as_ref().ok_or_else(|| SpatialError::Validation(format!("mechanism {} missing force", m.id)))?)?;
                let applicability = match &m.applicability.condition { Some(s) => Some(Expr::parse(s)?), None => None };
                let mut params = Vec::new();
                for p in &m.parameters {
                    let u = Unit::parse(&p.unit)?;
                    params.push((p.name.clone(), p.value, u.scale));
                }
                forces.push(CompiledForceMech { id: m.id.clone(), target, expr, applicability, params, bindings: m.bindings.clone(), priority: m.priority });
            } else if m.kind == MechanismKind::DiscreteUpdate {
                let mut eqs = Vec::new();
                for (target, src) in &m.equations {
                    if !world.state.discrete.iter().any(|d| &d.name == target) {
                        return Err(SpatialError::Unsupported(format!("mechanism {}: rapier backend discrete updates only support discrete targets", m.id)));
                    }
                    eqs.push((target.clone(), Expr::parse(src)?));
                }
                discrete_updates.push((m.id.clone(), m.priority, eqs));
            }
        }
        forces.sort_by(|a, b| (a.priority, &a.id).cmp(&(b.priority, &b.id)));

        let mut controls = BTreeMap::new();
        for c in &world.controls {
            if let Some(v) = c.value { controls.insert(c.name.clone(), v * Unit::parse(&c.unit)?.scale); }
        }
        let mut discrete = BTreeMap::new();
        for d in &world.state.discrete {
            let v = d.initial.clone().ok_or_else(|| SpatialError::UnknownState(format!("discrete.{}: initial unknown", d.name)))?;
            discrete.insert(d.name.clone(), v);
        }
        let extra_force: BTreeMap<String, [f64; 3]> = body_map.keys().map(|k| (k.clone(), [0.0; 3])).collect();
        let fp = world_fingerprint(&world);
        let state = RapierState { pw, time: 0.0, controls, discrete, extra_force, rng: options.seed ^ world.backend.seed, step_count: 0, event_log: Vec::new(), model_fingerprint: fp.clone() };
        let dt = world.backend.dt; let substeps = world.backend.substeps.max(1); let owns_gravity = world.backend.owns_gravity;
        let model = Arc::new(RapierModel {
            world, body_map, body_mass, collider_ids, forces, discrete_updates, dt, substeps, owns_gravity, fingerprint: fp,
        });
        Ok(RapierBackend { model, state, last_explain: Explanations::default() })
    }

    pub fn from_json(text: &str, options: &spatial_ir::SimOptions) -> Result<RapierBackend> {
        RapierBackend::from_world(World::from_json(text)?, options)
    }

    pub fn world(&self) -> &World { &self.model.world }
    pub fn time(&self) -> f64 { self.state.time }
    pub fn body_handles(&self) -> &BTreeMap<String, RigidBodyHandle> { &self.model.body_map }

    fn env_for(&self, target: Option<&str>, params: &[(String, Option<f64>, f64)], bindings: &BTreeMap<String, String>) -> Result<EvalEnv> {
        let mut env = EvalEnv::new();
        env.insert("t".into(), Value::Scalar(self.state.time));
        env.insert("time".into(), Value::Scalar(self.state.time));
        for (name, v) in &self.state.controls { env.insert(name.clone(), Value::Scalar(*v)); }
        for (name, v) in &self.state.discrete {
            match v {
                DiscreteValue::Bool(b) => { env.insert(name.clone(), Value::Bool(*b)); }
                DiscreteValue::Int(i) => { env.insert(name.clone(), Value::Scalar(*i as f64)); }
                DiscreteValue::Text(_) => { env.insert(name.clone(), Value::Scalar(0.0)); }
            }
        }
        for p in &self.model.world.parameters {
            if let Some(v) = p.value { env.insert(p.name.clone(), Value::Scalar(v * Unit::parse(&p.unit)?.scale)); }
        }
        if let Some(t) = target {
            if let Some(h) = self.model.body_map.get(t) {
                if let Some(body) = self.state.pw.bodies.get(*h) {
                    let tr = body.translation();
                    let lv = body.linvel();
                    env.insert("pos".into(), Value::Vec3(Vec3::new(tr.x as f64, tr.y as f64, tr.z as f64)));
                    env.insert("position".into(), Value::Vec3(Vec3::new(tr.x as f64, tr.y as f64, tr.z as f64)));
                    env.insert("vel".into(), Value::Vec3(Vec3::new(lv.x as f64, lv.y as f64, lv.z as f64)));
                    env.insert("velocity".into(), Value::Vec3(Vec3::new(lv.x as f64, lv.y as f64, lv.z as f64)));
                }
                if let Some(m) = self.model.body_mass.get(t) { env.insert("mass".into(), Value::Scalar(*m)); }
                env.insert("gravity".into(), Value::Vec3(Vec3::from_array(self.model.world.backend.gravity)));
                env.insert("dt".into(), Value::Scalar(self.model.dt));
            }
        }
        for (name, v, scale) in params {
            if let Some(val) = v { env.insert(name.clone(), Value::Scalar(val * scale)); } else { env.remove(name); }
        }
        for (local, source) in bindings {
            if let Some(v) = env.get(source).copied() { env.insert(local.clone(), v); }
            else { return Err(SpatialError::UnknownState(format!("mechanism binding `{local}` -> `{source}` unavailable/unknown"))); }
        }
        Ok(env)
    }

    fn apply_forces(&mut self, h: f64) -> Result<()> {
        // Reset persistent user forces, then apply declared external forces, extra action forces and force mechanisms once.
        let handles: Vec<RigidBodyHandle> = self.model.body_map.values().copied().collect();
        for hnd in &handles {
            if let Some(b) = self.state.pw.bodies.get_mut(*hnd) { b.reset_forces(true); }
        }
        for (id, hnd) in &self.model.body_map {
            let mut total = Vec3::from_array(*self.state.extra_force.get(id).unwrap_or(&[0.0, 0.0, 0.0]));
            if let Some(e) = self.model.world.entity(id) {
                if let Some(ext) = &e.external_force {
                    if let Some(v) = ext.value { total = total.add(Vec3::from_array(v).scale(Unit::parse(&ext.unit)?.scale)); }
                }
            }
            for fm in &self.model.forces {
                if &fm.target != id { continue; }
                let env = self.env_for(Some(id), &fm.params, &fm.bindings)?;
                if let Some(app) = &fm.applicability {
                    if !app.eval_bool(&env)? { continue; }
                }
                let f = fm.expr.eval_vec(&env)?;
                total = total.add(f);
            }
            if total != Vec3::ZERO {
                if let Some(b) = self.state.pw.bodies.get_mut(*hnd) {
                    b.add_force(Vector::new(total.x as f32, total.y as f32, total.z as f32), true);
                }
            }
        }
        let _ = h;
        Ok(())
    }

    fn apply_discrete_updates(&mut self) -> Result<()> {
        let mut updates = self.model.discrete_updates.clone();
        updates.sort_by(|a, b| (a.1, &a.0).cmp(&(b.1, &b.0)));
        for (_id, _prio, eqs) in updates {
            let env = self.env_for(None, &[], &BTreeMap::new())?;
            for (target, expr) in eqs {
                let dtype = self.model.world.state.discrete.iter().find(|d| &d.name == &target).map(|d| d.dtype.clone()).unwrap_or_else(|| "bool".into());
                let out = expr.eval(&env)?;
                let dv = match dtype.as_str() {
                    "bool" => DiscreteValue::Bool(out.as_bool()?),
                    "int" => DiscreteValue::Int(out.as_scalar("discrete update")?.round() as i64),
                    _ => return Err(SpatialError::Type("text discrete update unsupported".into())),
                };
                self.state.discrete.insert(target, dv);
            }
        }
        Ok(())
    }

    pub fn step(&mut self, requests: &[ActionRequest], dt: f64) -> Result<StepOutcome> {
        if !dt.is_finite() || dt <= 0.0 { return Err(SpatialError::Validation(format!("dt must be > 0, got {dt}"))); }
        if dt > 1.0 { return Err(SpatialError::Budget("single step dt > 1.0 s rejected by bounded substepping".into())); }
        let t_before = self.state.time;
        let mut applied = Vec::new();
        for req in requests {
            self.apply_action(req)?;
            applied.push(req.id.clone());
        }
        let substeps = self.model.substeps;
        let h = dt / substeps as f64;
        let mut events: Vec<(f64, String)> = Vec::new();
        for s in 0..substeps {
            self.apply_discrete_updates()?;
            self.apply_forces(h)?;
            self.state.pw.integration_parameters.dt = h as f32;
            self.state.pw.step();
            self.state.time = t_before + h * (s + 1) as f64;
            self.state.step_count += 1;
            // Record active contact events (stable ids, time ordered).
            if let Some(contacts) = self.contact_count() {
                if contacts > 0 { events.push((self.state.time, format!("contact_active:{contacts}"))); }
            }
        }
        self.state.rng = self.state.rng.wrapping_mul(6364136223846793005).wrapping_add(1);
        self.state.event_log.extend(events.clone());
        let constraints = self.evaluate_constraints()?;
        let mechanisms: Vec<String> = self.model.world.mechanisms.iter().filter(|m| m.enabled).map(|m| m.id.clone()).collect();
        let explain = Explanations {
            time_before: t_before, time_after: self.state.time, dt, integrator: "rapier_semi_implicit_impulse".into(),
            substeps, ownership: "rapier".into(), mechanisms, events: events.clone(), actions_applied: applied,
            constraints_ok: constraints.ok, diagnostics: vec!["Rapier 0.36.1 f32 enhanced-determinism; scalar ODE state not owned by backend".into()],
        };
        self.last_explain = explain.clone();
        Ok(StepOutcome { time: self.state.time, reward: None, terminated: false, events, constraints_ok: constraints.ok, explanation: explain })
    }

    fn apply_action(&mut self, req: &ActionRequest) -> Result<()> {
        let spec = self.model.world.actions.iter().find(|a| a.id == req.id || a.name.as_deref() == Some(req.id.as_str()))
            .ok_or_else(|| SpatialError::Validation(format!("unknown action `{}`", req.id)))?;
        let scale = Unit::parse(&spec.unit)?.scale;
        let input = req.value.or(spec.value);
        let check = |v: f64| -> Result<()> {
            if !v.is_finite() { return Err(SpatialError::NonFinite(format!("action {} value", spec.id))); }
            if let Some(lo) = spec.min { if v < lo { return Err(SpatialError::Validation(format!("action {} below min {lo}", spec.id))); } }
            if let Some(hi) = spec.max { if v > hi { return Err(SpatialError::Validation(format!("action {} above max {hi}", spec.id))); } }
            Ok(())
        };
        match spec.kind {
            ActionKind::Noop => {}
            ActionKind::SetControl => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_control missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires value", spec.id)))?;
                check(v)?;
                let ctrl = self.model.world.controls.iter().find(|c| &c.name == target).ok_or_else(|| SpatialError::Validation(format!("control {target} unknown")))?;
                if let Some(lo) = ctrl.min { if v < lo { return Err(SpatialError::Validation(format!("control {target} below min"))); } }
                if let Some(hi) = ctrl.max { if v > hi { return Err(SpatialError::Validation(format!("control {target} above max"))); } }
                self.state.controls.insert(target.clone(), v * scale);
            }
            ActionKind::SetDiscrete => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("set_discrete missing target".into()))?;
                let dv = req.discrete.clone().or_else(|| spec.discrete_value.clone()).ok_or_else(|| SpatialError::Validation(format!("action {} requires discrete value", spec.id)))?;
                let dspec = self.model.world.state.discrete.iter().find(|d| &d.name == target).ok_or_else(|| SpatialError::Validation(format!("discrete {target} unknown")))?;
                let ok = matches!((dspec.dtype.as_str(), &dv), ("bool", DiscreteValue::Bool(_)) | ("int", DiscreteValue::Int(_)) | ("text", DiscreteValue::Text(_)));
                if !ok { return Err(SpatialError::Validation(format!("action {} discrete type mismatch", spec.id))); }
                self.state.discrete.insert(target.clone(), dv);
            }
            ActionKind::SetScalar => return Err(SpatialError::Unsupported("set_scalar is not supported by Rapier backend (no scalar state)".into())),
            ActionKind::ApplyImpulse | ActionKind::SetVelocity | ActionKind::SetForce => {
                let target = spec.target.as_ref().ok_or_else(|| SpatialError::Validation("action missing target".into()))?;
                let v = input.ok_or_else(|| SpatialError::Validation(format!("action {} requires value", spec.id)))?;
                check(v)?;
                let hnd = *self.model.body_map.get(target).ok_or_else(|| SpatialError::Validation(format!("entity {target} has no rapier body")))?;
                let comp = spec.component.as_deref().ok_or_else(|| SpatialError::Validation(format!("action {} requires component", spec.id)))?;
                let ci = match comp { "x" => 0, "y" => 1, "z" => 2, _ => return Err(SpatialError::Validation(format!("unknown component {comp}"))) };
                let si = v * scale;
                match spec.kind {
                    ActionKind::ApplyImpulse => {
                        let mut impulse = [0.0f32; 3]; impulse[ci] = si as f32;
                        let body = self.state.pw.bodies.get_mut(hnd).ok_or_else(|| SpatialError::Backend("body handle invalid".into()))?;
                        let imp = Vector::new(impulse[0], impulse[1], impulse[2]);
                        if let Some(at) = spec.at_local {
                            let p = *body.position() * Vector::new(at[0] as f32, at[1] as f32, at[2] as f32);
                            body.apply_impulse_at_point(imp, p, true);
                        } else {
                            body.apply_impulse(imp, true);
                        }
                    }
                    ActionKind::SetVelocity => {
                        let body = self.state.pw.bodies.get_mut(hnd).ok_or_else(|| SpatialError::Backend("body handle invalid".into()))?;
                        let mut lv = body.linvel(); match ci { 0 => lv.x = si as f32, 1 => lv.y = si as f32, _ => lv.z = si as f32 }
                        body.set_linvel(lv, true);
                    }
                    ActionKind::SetForce => {
                        let f = self.state.extra_force.entry(target.clone()).or_insert([0.0; 3]);
                        f[ci] = si;
                    }
                    _ => {}
                }
            }
        }
        Ok(())
    }

    pub fn entity_position(&self, id: &str) -> Option<Vec3> {
        let h = self.model.body_map.get(id)?;
        let b = self.state.pw.bodies.get(*h)?;
        let t = b.translation();
        Some(Vec3::new(t.x as f64, t.y as f64, t.z as f64))
    }
    pub fn entity_linear_velocity(&self, id: &str) -> Option<Vec3> {
        let h = self.model.body_map.get(id)?;
        let b = self.state.pw.bodies.get(*h)?;
        let v = b.linvel();
        Some(Vec3::new(v.x as f64, v.y as f64, v.z as f64))
    }
    pub fn entity_angular_velocity(&self, id: &str) -> Option<Vec3> {
        let h = self.model.body_map.get(id)?;
        let b = self.state.pw.bodies.get(*h)?;
        let w = b.angvel();
        Some(Vec3::new(w.x as f64, w.y as f64, w.z as f64))
    }
    pub fn entity_orientation(&self, id: &str) -> Option<[f64; 4]> {
        let h = self.model.body_map.get(id)?;
        let b = self.state.pw.bodies.get(*h)?;
        let q = b.rotation();
        Some([q.w as f64, q.x as f64, q.y as f64, q.z as f64])
    }
    pub fn body_count(&self) -> usize { self.model.body_map.len() }

    pub fn contact_count(&self) -> Option<usize> {
        Some(self.state.pw.contact_pairs().filter(|p| p.has_any_active_contact()).count())
    }

    pub fn max_penetration(&self) -> f64 {
        let mut max = 0.0f64;
        for pair in self.state.pw.contact_pairs() {
            for m in pair.manifolds() {
                for pt in &m.points {
                    if pt.dist < 0.0 { max = max.max(-pt.dist as f64); }
                }
            }
        }
        max
    }

    pub fn snapshot_bytes(&self) -> Result<Vec<u8>> {
        bincode::serialize(&self.state).map_err(|e| SpatialError::Backend(format!("snapshot serialize: {e}")))
    }
    pub fn restore_bytes(&mut self, bytes: &[u8]) -> Result<()> {
        let state: RapierState = bincode::deserialize(bytes).map_err(|e| SpatialError::Backend(format!("snapshot deserialize: {e}")))?;
        if !state.model_fingerprint.is_empty() && state.model_fingerprint != self.model.fingerprint {
            return Err(SpatialError::StaleCertificate(format!("Rapier snapshot belongs to a different world/mechanism revision ({})", state.model_fingerprint)));
        }
        self.state = state;
        Ok(())
    }
    pub fn snapshot(&self) -> Result<Snapshot> {
        // Rapier snapshot represented by opaque bytes encoded into the common Snapshot state via JSON is not used;
        // callers should use snapshot_bytes for Rapier. This method returns an explicit error to avoid accidental mixing.
        Err(SpatialError::Unsupported("use RapierBackend::snapshot_bytes/restore_bytes for backend snapshots".into()))
    }
    pub fn fork(&self) -> Result<RapierBackend> {
        let bytes = self.snapshot_bytes()?;
        let mut child = RapierBackend { model: Arc::clone(&self.model), state: self.state_clone_via_bytes(&bytes)?, last_explain: self.last_explain.clone() };
        child.restore_bytes(&bytes)?;
        Ok(child)
    }
    fn state_clone_via_bytes(&self, _bytes: &[u8]) -> Result<RapierState> {
        bincode::deserialize(_bytes).map_err(|e| SpatialError::Backend(format!("snapshot deserialize: {e}")))
    }

    pub fn observe(&self) -> Result<Observation> {
        let mut values = BTreeMap::new();
        let mut schema = Vec::new();
        for obs in &self.model.world.observations {
            if !obs.observable { continue; }
            let scale = Unit::parse(&obs.unit)?.scale;
            let raw: Option<f64> = match obs.kind.as_str() {
                "entity_position" => {
                    let t = obs.target.as_ref().ok_or_else(|| SpatialError::Validation("observation missing target".into()))?;
                    self.entity_position(t).map(|p| match obs.property.as_deref().unwrap_or("x") { "x" => p.x, "y" => p.y, "z" => p.z, "norm" => p.norm(), _ => p.x })
                }
                "entity_velocity" => {
                    let t = obs.target.as_ref().ok_or_else(|| SpatialError::Validation("observation missing target".into()))?;
                    self.entity_linear_velocity(t).map(|p| match obs.property.as_deref().unwrap_or("x") { "x" => p.x, "y" => p.y, "z" => p.z, "norm" => p.norm(), _ => p.x })
                }
                "scalar" => {
                    let t = obs.target.as_ref().ok_or_else(|| SpatialError::Validation("observation missing target".into()))?;
                    self.state.controls.get(t).copied().or_else(|| self.state.discrete.get(t).map(|d| match d { DiscreteValue::Bool(b) => if *b { 1.0 } else { 0.0 }, DiscreteValue::Int(i) => *i as f64, DiscreteValue::Text(_) => f64::NAN }))
                }
                other => return Err(SpatialError::Unsupported(format!("rapier observation kind `{other}` unsupported"))),
            };
            values.insert(obs.id.clone(), raw.map(|v| v / scale).unwrap_or(f64::NAN));
            schema.push(obs.id.clone());
        }
        Ok(Observation { time: self.state.time, values, schema, noisy: false })
    }

    pub fn available_actions(&self) -> &[ActionSpec] { &self.model.world.actions }

    pub fn evaluate_constraints(&self) -> Result<ConstraintReport> {
        let mut checks = Vec::new();
        let mut ok = true;
        let positions: HashMap<String, Vec3> = self.model.body_map.keys().filter_map(|id| self.entity_position(id).map(|p| (id.clone(), p))).collect();
        for c in &self.model.world.constraints {
            if !c.active { continue; }
            match c.kind {
                ConstraintKind::JointDistance => {
                    let (Some(a), Some(b)) = (&c.entity_a, &c.entity_b) else { continue; };
                    let Some(dq) = &c.distance else { continue; };
                    let Some(dt) = dq.value else { continue; };
                    let target = dt * Unit::parse(&dq.unit)?.scale;
                    let (Some(pa), Some(pb)) = (positions.get(a), positions.get(b)) else { continue; };
                    let residual = pa.distance(*pb) - target;
                    let holds = residual.abs() <= c.tolerance;
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "joint_distance".into(), holds, residual: Some(residual), tolerance: c.tolerance, message: format!("distance {} vs target {target}", pa.distance(*pb)) });
                }
                ConstraintKind::NonPenetration => {
                    let max_pen = self.max_penetration();
                    let holds = max_pen <= c.tolerance;
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "nonpenetration".into(), holds, residual: Some(max_pen), tolerance: c.tolerance, message: format!("max contact penetration {max_pen:.6e} m") });
                }
                ConstraintKind::Custom => {
                    let Some(src) = &c.expr else { continue; };
                    let expr = Expr::parse(src)?;
                    let env = self.env_for(None, &[], &BTreeMap::new())?;
                    let holds = expr.eval_bool(&env)?;
                    if !holds && c.hard { ok = false; }
                    checks.push(ConstraintCheck { id: c.id.clone(), kind: "custom".into(), holds, residual: None, tolerance: c.tolerance, message: format!("custom `{src}` = {holds}") });
                }
                ConstraintKind::Relationship => {}
            }
        }
        for rel in &self.model.world.relationships {
            let res = evaluate_relationship(&self.model.world, rel, &positions)?;
            if !res.holds { ok = false; }
            checks.push(ConstraintCheck { id: rel.id.clone(), kind: format!("relationship:{}", rel.relation), holds: res.holds, residual: Some(res.margin), tolerance: rel.tolerance.unwrap_or(1e-3), message: res.detail });
        }
        Ok(ConstraintReport { ok, checks })
    }

    pub fn get_uncertainty(&self) -> UncertaintyReport {
        UncertaintyReport {
            entries: self.model.world.uncertainty.clone(),
            unknown_quantities: Vec::new(),
            missing_information: missing_information(&self.model.world),
            validated_against: self.model.world.validation_scope.validated_against.clone(),
            validation_limitations: self.model.world.validation_scope.limitations.clone(),
            extrapolation_risk: Vec::new(),
        }
    }

    pub fn explain_transition(&self) -> &Explanations { &self.last_explain }

    pub fn run(&mut self, steps: usize, dt: f64) -> Result<()> {
        for _ in 0..steps { self.step(&[], dt)?; }
        Ok(())
    }
}


fn resolve_frames(world: &World) -> Result<HashMap<String, Transform>> {
    let mut parents = HashMap::new();
    let mut local = HashMap::new();
    for f in &world.frames {
        parents.insert(f.id.clone(), f.parent.clone());
        local.insert(f.id.clone(), f.transform);
    }
    spatial_ir::geom::resolve_world_transforms(&parents, &local)
}

fn scale_shape(shape: &Shape, s: f64) -> Result<Shape> {
    if (s - 1.0).abs() < 1e-12 { return Ok(shape.clone()); }
    let pos = |v: f64, ctx: &str| -> Result<f64> {
        let x = v * s;
        if x > 0.0 && x.is_finite() { Ok(x) } else { Err(SpatialError::Validation(format!("scaled {ctx} must be > 0"))) }
    };
    match shape {
        Shape::Point => Ok(Shape::Point),
        Shape::Line { length } => Ok(Shape::Line { length: pos(*length, "line")? }),
        Shape::Plane { normal, offset } => Ok(Shape::Plane { normal: *normal, offset: *offset * s }),
        Shape::Sphere { radius } => Ok(Shape::Sphere { radius: pos(*radius, "radius")? }),
        Shape::Box { half_extents } => Ok(Shape::Box { half_extents: [pos(half_extents[0], "box")?, pos(half_extents[1], "box")?, pos(half_extents[2], "box")?] }),
        Shape::Capsule { radius, half_height } => Ok(Shape::Capsule { radius: pos(*radius, "capsule radius")?, half_height: pos(*half_height, "capsule half_height")? }),
        Shape::Cylinder { radius, half_height } => Ok(Shape::Cylinder { radius: pos(*radius, "cylinder radius")?, half_height: pos(*half_height, "cylinder half_height")? }),
        Shape::Convex { points } => Ok(Shape::Convex { points: points.iter().map(|p| [p[0] * s, p[1] * s, p[2] * s]).collect() }),
        Shape::Mesh { points, triangles } => Ok(Shape::Mesh { points: points.iter().map(|p| [p[0] * s, p[1] * s, p[2] * s]).collect(), triangles: triangles.clone() }),
        Shape::Compound { children } => Ok(Shape::Compound { children: children.iter().map(|c| Ok(CompoundChild { transform: c.transform, shape: scale_shape(&c.shape, s)? })).collect::<Result<_>>()? }),
    }
}

fn collider_from_shape(shape: &Shape, friction: f32, restitution: f32, sensor: bool, local_pose: Pose) -> Result<Option<ColliderBuilder>> {
    let b = match shape {
        Shape::Sphere { radius } => ColliderBuilder::ball(*radius as f32),
        Shape::Box { half_extents } => ColliderBuilder::cuboid(half_extents[0] as f32, half_extents[1] as f32, half_extents[2] as f32),
        Shape::Capsule { radius, half_height } => {
            // Spatial IR capsule axis is local Z; Rapier capsule_z matches.
            ColliderBuilder::capsule_z(*half_height as f32, *radius as f32)
        }
        Shape::Cylinder { radius, half_height } => {
            // Rapier cylinder axis is local Y; rotate Y -> Z with a local pose.
            let rot = Rotation::from_rotation_x(std::f32::consts::FRAC_PI_2);
            ColliderBuilder::cylinder(*half_height as f32, *radius as f32).position(Pose::from_parts(local_pose.translation, local_pose.rotation * rot))
        }
        Shape::Convex { points } => {
            let pts: Vec<Vector> = points.iter().map(|p| Vector::new(p[0] as f32, p[1] as f32, p[2] as f32)).collect();
            ColliderBuilder::convex_hull(&pts).ok_or_else(|| SpatialError::Validation("convex hull construction failed".into()))?
        }
        Shape::Mesh { points, triangles } => {
            let verts: Vec<Vector> = points.iter().map(|p| Vector::new(p[0] as f32, p[1] as f32, p[2] as f32)).collect();
            ColliderBuilder::trimesh(verts, triangles.clone()).map_err(|e| SpatialError::Validation(format!("trimesh collider failed: {e:?}")))?
        }
        Shape::Point | Shape::Line { .. } | Shape::Plane { .. } => return Ok(None),
        Shape::Compound { .. } => return Err(SpatialError::Validation("compound must be flattened first".into())),
    };
    let b = b.position(local_pose).friction(friction).restitution(restitution).density(0.0).sensor(sensor);
    Ok(Some(b))
}

fn flatten_colliders(shape: &Shape, local: Transform, uniform_scale: f64, friction: f32, restitution: f32, sensor: bool, out: &mut Vec<ColliderBuilder>) -> Result<()> {
    let world_shape = scale_shape(shape, uniform_scale)?;
    match &world_shape {
        Shape::Compound { children } => {
            for c in children {
                let child_local = local.compose(&c.transform);
                flatten_colliders(&c.shape, child_local, 1.0, friction, restitution, sensor, out)?;
            }
        }
        _ => {
            let pose = Pose::from_parts(vec3(local.translation, "collider translation")?, quat_from_sf(local.rotation));
            if let Some(b) = collider_from_shape(&world_shape, friction, restitution, sensor, pose)? { out.push(b); }
        }
    }
    Ok(())
}
