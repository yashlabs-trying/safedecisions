use crate::geom::{Shape, Transform};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const SPATIAL_IR_VERSION: &str = "0.1.0";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct World {
    #[serde(default = "default_ir_version")]
    pub ir_version: String,
    pub name: String,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub units: UnitSystem,
    #[serde(default)]
    pub backend: BackendSpec,
    #[serde(default)]
    pub frames: Vec<Frame>,
    #[serde(default)]
    pub entities: Vec<Entity>,
    #[serde(default)]
    pub state: WorldStateSpec,
    #[serde(default)]
    pub controls: Vec<ControlVar>,
    #[serde(default)]
    pub parameters: Vec<Parameter>,
    #[serde(default)]
    pub mechanisms: Vec<Mechanism>,
    #[serde(default)]
    pub actions: Vec<ActionSpec>,
    #[serde(default)]
    pub joints: Vec<JointSpec>,
    #[serde(default)]
    pub constraints: Vec<ConstraintSpec>,
    #[serde(default)]
    pub invariants: Vec<InvariantSpec>,
    #[serde(default)]
    pub relationships: Vec<Relationship>,
    #[serde(default)]
    pub observations: Vec<ObservationSpec>,
    #[serde(default)]
    pub uncertainty: Vec<UncertaintyEntry>,
    #[serde(default)]
    pub validation_scope: ValidationScope,
    #[serde(default)]
    pub provenance: Provenance,
    #[serde(default)]
    pub memory_refs: Vec<String>,
    /// Optional reward expression (numeric) evaluated on agent observations/state.
    #[serde(default)]
    pub reward: Option<String>,
    /// Optional termination expression (bool).
    #[serde(default)]
    pub termination: Option<String>,
    #[serde(default)]
    pub extra: serde_json::Value,
}

fn default_ir_version() -> String { SPATIAL_IR_VERSION.to_string() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UnitSystem {
    #[serde(default = "one")] pub length: String,
    #[serde(default = "one")] pub mass: String,
    #[serde(default = "one")] pub time: String,
    #[serde(default = "one")] pub angle: String,
    #[serde(default = "one")] pub temperature: String,
    /// "Z" or "Y" (up-axis convention).
    #[serde(default = "default_up_axis")]
    pub up_axis: String,
    /// "right" or "left".
    #[serde(default = "default_handedness")]
    pub handedness: String,
}
fn one() -> String { "1".into() }
fn default_up_axis() -> String { "Z".into() }
fn default_handedness() -> String { "right".into() }
impl Default for UnitSystem {
    fn default() -> Self {
        UnitSystem { length: "m".into(), mass: "kg".into(), time: "s".into(), angle: "rad".into(), temperature: "K".into(), up_axis: "Z".into(), handedness: "right".into() }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BackendSpec {
    /// "internal" (core ODE/force engine), "rapier", "mujoco", "reference".
    #[serde(default = "default_backend_kind")]
    pub kind: String,
    #[serde(default)] pub gravity: [f64; 3],
    #[serde(default)] pub owns_gravity: bool,
    #[serde(default = "default_precision")] pub precision: String,
    #[serde(default = "default_method")] pub method: String,
    #[serde(default = "default_dt")] pub dt: f64,
    #[serde(default = "default_substeps")] pub substeps: usize,
    #[serde(default = "default_solver_iterations")] pub solver_iterations: usize,
    #[serde(default)] pub max_steps: usize,
    #[serde(default)] pub seed: u64,
}
fn default_backend_kind() -> String { "internal".into() }
fn default_precision() -> String { "f64".into() }
fn default_method() -> String { "rk4".into() }
fn default_dt() -> f64 { 1.0 / 60.0 }
fn default_substeps() -> usize { 1 }
fn default_solver_iterations() -> usize { 4 }
impl Default for BackendSpec {
    fn default() -> Self {
        BackendSpec { kind: default_backend_kind(), gravity: [0.0, 0.0, 0.0], owns_gravity: false, precision: default_precision(), method: default_method(), dt: default_dt(), substeps: 1, solver_iterations: 4, max_steps: 1_000_000, seed: 0 }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProvenanceKind {
    Observed,
    Measured,
    Imported,
    Modeled,
    Learned,
    AssumedDefault,
    Conditional,
    Derived,
    Unknown,
}
impl Default for ProvenanceKind { fn default() -> Self { ProvenanceKind::Unknown } }

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Uncertainty {
    #[serde(default)] pub kind: Option<String>,
    #[serde(default)] pub std: Option<f64>,
    #[serde(default)] pub relative: Option<f64>,
    #[serde(default)] pub interval: Option<[f64; 2]>,
    #[serde(default)] pub note: Option<String>,
}

/// A physical quantity with explicit provenance and optional uncertainty.
/// `value: None` means UNKNOWN; missing values are never filled with defaults.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Quantity {
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default = "one")]
    pub unit: String,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default)]
    pub note: Option<String>,
    #[serde(default)]
    pub source: Option<String>,
}
impl Default for Quantity {
    fn default() -> Self { Quantity { value: None, unit: "1".into(), provenance: ProvenanceKind::Unknown, uncertainty: None, note: None, source: None } }
}
impl Quantity {
    pub fn known(value: f64, unit: &str, provenance: ProvenanceKind) -> Quantity {
        Quantity { value: Some(value), unit: unit.into(), provenance, uncertainty: None, note: None, source: None }
    }
    pub fn unknown(unit: &str) -> Quantity {
        Quantity { value: None, unit: unit.into(), provenance: ProvenanceKind::Unknown, uncertainty: None, note: None, source: None }
    }
    pub fn is_known(&self) -> bool { self.value.is_some() && self.provenance != ProvenanceKind::Unknown }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VecQuantity {
    #[serde(default)]
    pub value: Option<[f64; 3]>,
    #[serde(default = "one")]
    pub unit: String,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default)]
    pub note: Option<String>,
}
impl Default for VecQuantity {
    fn default() -> Self { VecQuantity { value: None, unit: "1".into(), provenance: ProvenanceKind::Unknown, uncertainty: None, note: None } }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuatQuantity {
    /// Scalar-first quaternion (w, x, y, z).
    #[serde(default)]
    pub value: Option<[f64; 4]>,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default)]
    pub note: Option<String>,
}
impl Default for QuatQuantity {
    fn default() -> Self { QuatQuantity { value: None, provenance: ProvenanceKind::Unknown, uncertainty: None, note: None } }
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct InertiaSpec {
    /// Full 3x3 tensor in the entity's local frame, kg*m^2.
    #[serde(default)]
    pub tensor: Option<[[f64; 3]; 3]>,
    #[serde(default = "default_inertia_unit")]
    pub unit: String,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default)]
    pub note: Option<String>,
}
fn default_inertia_unit() -> String { "kg*m^2".into() }

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct MaterialSpec {
    #[serde(default)] pub name: Option<String>,
    #[serde(default)] pub density: Option<Quantity>,
    #[serde(default)] pub friction: Option<Quantity>,
    #[serde(default)] pub restitution: Option<Quantity>,
    #[serde(default)] pub thermal_conductivity: Option<Quantity>,
    #[serde(default)] pub specific_heat: Option<Quantity>,
    #[serde(default)] pub provenance: ProvenanceKind,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct CollisionSpec {
    #[serde(default = "default_true")] pub enabled: bool,
    #[serde(default)] pub friction: Option<Quantity>,
    #[serde(default)] pub restitution: Option<Quantity>,
    #[serde(default)] pub sensor: bool,
}
fn default_true() -> bool { true }

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EntityKind {
    RigidBody,
    Static,
    Kinematic,
    Region,
    Field,
    Frame,
    Abstract,
}
impl Default for EntityKind { fn default() -> Self { EntityKind::RigidBody } }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Entity {
    pub id: String,
    #[serde(default)]
    pub entity_type: Option<String>,
    #[serde(default)]
    pub kind: EntityKind,
    #[serde(default)]
    pub parent: Option<String>,
    #[serde(default)]
    pub transform: Transform,
    #[serde(default)]
    pub geometry: Option<Shape>,
    #[serde(default)]
    pub mass: Option<Quantity>,
    #[serde(default)]
    pub center_of_mass: Option<[f64; 3]>,
    #[serde(default)]
    pub inertia: Option<InertiaSpec>,
    #[serde(default)]
    pub material: Option<MaterialSpec>,
    #[serde(default)]
    pub collision: Option<CollisionSpec>,
    /// World-frame initial position; must agree with `transform.translation` if both set.
    #[serde(default)]
    pub position: Option<VecQuantity>,
    #[serde(default)]
    pub orientation: Option<QuatQuantity>,
    #[serde(default)]
    pub linear_velocity: Option<VecQuantity>,
    #[serde(default)]
    pub angular_velocity: Option<VecQuantity>,
    #[serde(default)]
    pub external_force: Option<VecQuantity>,
    #[serde(default)]
    pub connections: Vec<String>,
    #[serde(default)]
    pub internal_state: BTreeMap<String, Quantity>,
    #[serde(default)]
    pub evidence: Vec<EvidenceRef>,
    #[serde(default)]
    pub uncertainty: Vec<UncertaintyEntry>,
    #[serde(default)]
    pub provenance: Option<Provenance>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Frame {
    pub id: String,
    #[serde(default)]
    pub parent: Option<String>,
    #[serde(default)]
    pub transform: Transform,
    #[serde(default)]
    pub description: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct WorldStateSpec {
    #[serde(default)]
    pub scalars: Vec<ScalarState>,
    #[serde(default)]
    pub discrete: Vec<DiscreteState>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScalarState {
    pub name: String,
    #[serde(default = "one")] pub unit: String,
    #[serde(default)] pub initial: Option<f64>,
    #[serde(default)] pub provenance: ProvenanceKind,
    #[serde(default)] pub uncertainty: Option<Uncertainty>,
    #[serde(default)] pub description: Option<String>,
    #[serde(default)] pub bounds: Option<[f64; 2]>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", content = "value", rename_all = "snake_case")]
pub enum DiscreteValue {
    Bool(bool),
    Int(i64),
    Text(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DiscreteState {
    pub name: String,
    /// "bool", "int", or "text".
    #[serde(default = "default_discrete_type")]
    pub dtype: String,
    #[serde(default)]
    pub initial: Option<DiscreteValue>,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub enum_values: Vec<String>,
}
fn default_discrete_type() -> String { "bool".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ControlVar {
    pub name: String,
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default = "one")] pub unit: String,
    #[serde(default)] pub min: Option<f64>,
    #[serde(default)] pub max: Option<f64>,
    #[serde(default)] pub provenance: ProvenanceKind,
    #[serde(default)] pub uncertainty: Option<Uncertainty>,
    #[serde(default)] pub description: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Parameter {
    pub name: String,
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default = "one")] pub unit: String,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default)]
    pub min: Option<f64>,
    #[serde(default)]
    pub max: Option<f64>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub source: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VarDecl {
    pub name: String,
    /// "scalar", "vec3", or "bool".
    #[serde(default = "default_var_type")]
    pub value_type: String,
    #[serde(default = "one")]
    pub unit: String,
    #[serde(default)]
    pub description: Option<String>,
}
fn default_var_type() -> String { "scalar".into() }

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MechanismKind {
    Ode,
    Force,
    Algebraic,
    DiscreteUpdate,
    Event,
    Gravity,
}
impl Default for MechanismKind { fn default() -> Self { MechanismKind::Ode } }

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Applicability {
    #[serde(default)]
    pub condition: Option<String>,
    #[serde(default)]
    pub scope: Option<String>,
    #[serde(default)]
    pub assumptions: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EffectSpec {
    pub target: String,
    pub expr: String,
    /// "assign" (default) or "add".
    #[serde(default = "default_assign")]
    pub mode: String,
}
fn default_assign() -> String { "assign".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Mechanism {
    pub id: String,
    #[serde(default = "default_version")]
    pub version: String,
    #[serde(default)]
    pub family: String,
    #[serde(default)]
    pub kind: MechanismKind,
    #[serde(default)]
    pub description: Option<String>,
    /// Entity id for force/gravity mechanisms, or "global".
    #[serde(default)]
    pub target: Option<String>,
    #[serde(default)]
    pub parameters: Vec<Parameter>,
    /// Local input declarations (state/control/parameter/builtin variables).
    #[serde(default)]
    pub inputs: Vec<VarDecl>,
    #[serde(default)]
    pub outputs: Vec<VarDecl>,
    /// local input name -> world scalar/control/parameter/entity builtin source.
    #[serde(default)]
    pub bindings: BTreeMap<String, String>,
    /// ODE derivative targets: local state/input name or world scalar name -> expression.
    #[serde(default)]
    pub derivatives: BTreeMap<String, String>,
    /// Force expression (vec3, N) for kind=force/gravity.
    #[serde(default)]
    pub force: Option<String>,
    /// Algebraic expression assigned to the mechanism output binding target.
    #[serde(default)]
    pub expression: Option<String>,
    /// Algebraic/discrete equations: target name -> expression.
    #[serde(default)]
    pub equations: BTreeMap<String, String>,
    /// Event guard expression (bool).
    #[serde(default)]
    pub guard: Option<String>,
    /// Event effects.
    #[serde(default)]
    pub effects: Vec<EffectSpec>,
    #[serde(default)]
    pub priority: i32,
    #[serde(default)]
    pub method: Option<String>,
    #[serde(default)]
    pub supported_methods: Vec<String>,
    #[serde(default)]
    pub applicability: Applicability,
    #[serde(default)]
    pub evidence: Vec<EvidenceRef>,
    #[serde(default)]
    pub limitations: Vec<String>,
    #[serde(default)]
    pub validation_scope: ValidationScope,
    #[serde(default)]
    pub uncertainty: Option<Uncertainty>,
    #[serde(default = "default_true")]
    pub enabled: bool,
    /// True when the execution backend owns this mechanism (e.g. Rapier gravity).
    #[serde(default)]
    pub backend_owned: bool,
    #[serde(default)]
    pub provenance: ProvenanceKind,
}
fn default_version() -> String { "1.0.0".into() }

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ActionKind {
    SetScalar,
    SetControl,
    SetDiscrete,
    ApplyImpulse,
    SetVelocity,
    SetForce,
    Noop,
}
impl Default for ActionKind { fn default() -> Self { ActionKind::Noop } }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ActionSpec {
    pub id: String,
    #[serde(default)]
    pub name: Option<String>,
    pub kind: ActionKind,
    /// Entity id or world-state variable name.
    #[serde(default)]
    pub target: Option<String>,
    /// "x", "y", "z" for vector targets.
    #[serde(default)]
    pub component: Option<String>,
    #[serde(default = "one")]
    pub unit: String,
    #[serde(default)]
    pub min: Option<f64>,
    #[serde(default)]
    pub max: Option<f64>,
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default)]
    pub discrete_value: Option<DiscreteValue>,
    /// Optional application point in the entity's local frame.
    #[serde(default)]
    pub at_local: Option<[f64; 3]>,
    #[serde(default)]
    pub duration: Option<f64>,
    #[serde(default)]
    pub description: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ConstraintKind {
    JointDistance,
    NonPenetration,
    Custom,
    Relationship,
}
impl Default for ConstraintKind { fn default() -> Self { ConstraintKind::Custom } }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConstraintSpec {
    pub id: String,
    #[serde(default)]
    pub kind: ConstraintKind,
    #[serde(default)]
    pub entity_a: Option<String>,
    #[serde(default)]
    pub entity_b: Option<String>,
    #[serde(default)]
    pub distance: Option<Quantity>,
    #[serde(default)]
    pub expr: Option<String>,
    #[serde(default)]
    pub unit: Option<String>,
    #[serde(default = "default_tol")]
    pub tolerance: f64,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub assumptions: Vec<String>,
    #[serde(default = "default_true")]
    pub hard: bool,
    #[serde(default)]
    pub active: bool,
}
fn default_tol() -> f64 { 1e-6 }
impl Default for ConstraintSpec {
    fn default() -> Self {
        ConstraintSpec { id: String::new(), kind: ConstraintKind::Custom, entity_a: None, entity_b: None, distance: None, expr: None, unit: None, tolerance: 1e-6, description: None, assumptions: vec![], hard: true, active: true }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JointSpec {
    pub id: String,
    /// "fixed", "revolute", "spherical", or "prismatic".
    pub kind: String,
    pub entity_a: String,
    pub entity_b: String,
    #[serde(default)]
    pub anchor_a: [f64; 3],
    #[serde(default)]
    pub anchor_b: [f64; 3],
    /// Joint axis in local frames (used by revolute/prismatic).
    #[serde(default = "default_joint_axis")]
    pub axis: [f64; 3],
    /// Optional limits [min, max] in rad (revolute) or m (prismatic).
    #[serde(default)]
    pub limits: Option<[f64; 2]>,
    #[serde(default)]
    pub motor: Option<JointMotorSpec>,
    #[serde(default)]
    pub contacts_enabled: bool,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub provenance: ProvenanceKind,
}
fn default_joint_axis() -> [f64; 3] { [0.0, 0.0, 1.0] }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JointMotorSpec {
    #[serde(default)]
    pub target_velocity: f64,
    /// Motor gain/factor; must be > 0.
    #[serde(default = "default_motor_factor")]
    pub factor: f64,
    #[serde(default)]
    pub max_force: Option<f64>,
    #[serde(default)]
    pub target_position: Option<f64>,
    #[serde(default)]
    pub stiffness: Option<f64>,
    #[serde(default)]
    pub damping: Option<f64>,
}
fn default_motor_factor() -> f64 { 1.0 }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InvariantSpec {
    pub id: String,
    /// "energy", "momentum", "mass", "custom", or "joint".
    #[serde(default = "default_inv_kind")]
    pub kind: String,
    #[serde(default)]
    pub expression: Option<String>,
    #[serde(default)]
    pub unit: Option<String>,
    /// For energy: dissipation expression (power, W). Empty/None means conservative.
    #[serde(default)]
    pub dissipation: Option<String>,
    /// For energy: external work rate expression (power, W).
    #[serde(default)]
    pub external_power: Option<String>,
    /// Whether the isolated/conservative assumption applies.
    #[serde(default)]
    pub isolated: bool,
    #[serde(default = "default_tol")]
    pub tolerance: f64,
    #[serde(default = "default_tol")]
    pub relative_tolerance: f64,
    #[serde(default)]
    pub assumptions: Vec<String>,
    #[serde(default)]
    pub description: Option<String>,
}
fn default_inv_kind() -> String { "custom".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Relationship {
    pub id: String,
    /// above, below, inside, outside, near, far, on_top_of, attached_to, intersecting, facing, between.
    pub relation: String,
    pub entities: Vec<String>,
    /// "exact" | "region" | "sampled" | "constraint"
    #[serde(default = "default_constraint_mode")]
    pub mode: String,
    #[serde(default)]
    pub clearance: Option<Quantity>,
    #[serde(default)]
    pub threshold: Option<Quantity>,
    #[serde(default)]
    pub tolerance: Option<f64>,
    #[serde(default)]
    pub direction: Option<[f64; 3]>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub provenance: ProvenanceKind,
    #[serde(default)]
    pub evidence: Vec<EvidenceRef>,
}
fn default_constraint_mode() -> String { "constraint".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ObservationSpec {
    pub id: String,
    /// "scalar", "entity_position", "entity_velocity", "entity_orientation", "entity_discrete", "custom".
    #[serde(default = "default_obs_kind")]
    pub kind: String,
    #[serde(default)]
    pub target: Option<String>,
    #[serde(default)]
    pub property: Option<String>,
    #[serde(default = "one")]
    pub unit: String,
    #[serde(default)]
    pub noise: Option<Uncertainty>,
    #[serde(default)]
    pub latency: Option<f64>,
    #[serde(default = "default_true")]
    pub observable: bool,
    #[serde(default)]
    pub description: Option<String>,
}
fn default_obs_kind() -> String { "scalar".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UncertaintyEntry {
    pub id: String,
    pub target: String,
    #[serde(default)]
    pub kind: String,
    #[serde(default)]
    pub statement: String,
    #[serde(default)]
    pub value: Option<f64>,
    #[serde(default)]
    pub unit: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct EvidenceRef {
    pub id: String,
    #[serde(default)]
    pub kind: String,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub uri: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Provenance {
    #[serde(default)]
    pub source: Option<String>,
    #[serde(default)]
    pub kind: ProvenanceKind,
    #[serde(default)]
    pub imported_from: Option<String>,
    #[serde(default)]
    pub upstream_commit: Option<String>,
    #[serde(default)]
    pub assumptions: Vec<String>,
    #[serde(default)]
    pub notes: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ValidationScope {
    #[serde(default)]
    pub validated_against: Vec<String>,
    #[serde(default)]
    pub parameter_ranges: BTreeMap<String, [f64; 2]>,
    #[serde(default)]
    pub horizon_s: Option<f64>,
    #[serde(default)]
    pub methods: Vec<String>,
    #[serde(default)]
    pub assumptions: Vec<String>,
    #[serde(default)]
    pub limitations: Vec<String>,
    #[serde(default)]
    pub evidence_ids: Vec<String>,
    #[serde(default)]
    pub certificate: Option<Certificate>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Certificate {
    pub id: String,
    pub mechanism_id: String,
    pub mechanism_version: String,
    /// FNV-1a 64 fingerprint of the canonical mechanism definition.
    pub mechanism_fingerprint: String,
    pub evidence_ids: Vec<String>,
    pub validated_against: Vec<String>,
    pub max_observed_error: Option<f64>,
    pub issued_by: String,
    pub algorithm_version: String,
}

/// Deterministic canonical fingerprint of an entire world definition (FNV-1a 64 over JSON).
pub fn world_fingerprint(w: &World) -> String {
    let s = serde_json::to_string(w).unwrap_or_default();
    let mut h: u64 = 0xcbf29ce484222325;
    for b in s.as_bytes() { h ^= *b as u64; h = h.wrapping_mul(0x100000001b3); }
    format!("fnv1a64:{h:016x}")
}

/// Deterministic canonical fingerprint of a mechanism (FNV-1a 64 over JSON).
pub fn mechanism_fingerprint(m: &Mechanism) -> String {
    // Exclude the certificate itself so the fingerprint is a well-defined content hash.
    let mut canonical = m.clone();
    canonical.validation_scope.certificate = None;
    let s = serde_json::to_string(&canonical).unwrap_or_default();
    let mut h: u64 = 0xcbf29ce484222325;
    for b in s.as_bytes() {
        h ^= *b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("fnv1a64:{h:016x}")
}

impl World {
    pub fn from_json(text: &str) -> crate::error::Result<World> {
        let w: World = serde_json::from_str(text).map_err(|e| crate::error::SpatialError::Schema(e.to_string()))?;
        Ok(w)
    }
    pub fn to_json(&self) -> String { serde_json::to_string_pretty(self).unwrap_or_default() }
    pub fn entity(&self, id: &str) -> Option<&Entity> { self.entities.iter().find(|e| e.id == id) }
    pub fn parameter(&self, name: &str) -> Option<&Parameter> { self.parameters.iter().find(|p| p.name == name) }
}
