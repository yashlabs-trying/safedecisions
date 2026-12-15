use serde_json::{json, Value};
use spatial_ir::*;
use spatial_ir::expr::Expr;
use spatial_ir::geom::{Quat, Shape, Transform, Vec3, validate_inertia};
use spatial_ir::relationships::evaluate_relationship;
use spatial_ir::units::Unit;
use spatial_ir::model::*;
use std::collections::HashMap;

fn base_world() -> World {
    let mut w = scene::default_world();
    w.name = "rep_check".into();
    w
}

fn entity(id: &str, kind: EntityKind, shape: Shape, pos: [f64;3]) -> Entity {
    Entity { id: id.into(), entity_type: None, kind, parent: None, transform: Transform::new(pos, [1.0,0.0,0.0,0.0]), geometry: Some(shape), mass: Some(Quantity::known(1.0,"kg",ProvenanceKind::Modeled)), center_of_mass: Some([0.0;3]), inertia: None, material: None, collision: None, position: None, orientation: None, linear_velocity: None, angular_velocity: None, external_force: None, connections: vec![], internal_state: Default::default(), evidence: vec![], uncertainty: vec![], provenance: None }
}

fn rel_world(relation: &str, entities: Vec<Entity>, args: impl FnOnce(&mut Relationship)) -> (World, Relationship) {
    let mut w = base_world();
    w.entities = entities;
    let mut r = Relationship { id: "r".into(), relation: relation.into(), entities: w.entities.iter().map(|e| e.id.clone()).collect(), mode: "constraint".into(), clearance: None, threshold: None, tolerance: Some(1e-6), direction: None, description: None, provenance: ProvenanceKind::Modeled, evidence: vec![] };
    args(&mut r);
    w.relationships.push(r.clone());
    (w, r)
}

fn main() {
    let mut checks: Vec<Value> = Vec::new();
    let mut push = |name: &str, pass: bool, detail: String| {
        checks.push(json!({"scenario": name, "pass": pass, "detail": detail}));
    };
    // Units & dimensions.
    push("units_deg_to_rad", (Unit::parse("deg").unwrap().scale - std::f64::consts::PI/180.0).abs() < 1e-15, "1 deg = pi/180 rad".into());
    push("units_cm_to_m", (Unit::parse("cm").unwrap().scale - 0.01).abs() < 1e-15, "1 cm = 0.01 m".into());
    push("units_force_dimension", Unit::parse("N").unwrap().dim == Unit::parse("kg*m/s^2").unwrap().dim, "N == kg*m/s^2".into());
    push("units_mass_vs_weight_distinct", Unit::parse("kg").unwrap().dim != Unit::parse("N").unwrap().dim, "kg and N distinct".into());
    let mut tenv = std::collections::HashMap::new();
    tenv.insert("v".to_string(), spatial_ir::expr::Type::Scalar(Unit::parse("m/s").unwrap().dim));
    tenv.insert("m".to_string(), spatial_ir::expr::Type::Scalar(Unit::parse("kg").unwrap().dim));
    push("reject_velocity_plus_mass", Expr::compile("v + m", &tenv).is_err(), "dimension mismatch rejected".into());
    push("reject_sin_of_velocity", Expr::compile("sin(v)", &tenv).is_err(), "sin requires angle".into());
    push("reject_nonfinite_quantity", spatial_ir::units::to_si(f64::NAN, "m").is_err(), "NaN rejected".into());
    push("reject_unnormalized_quaternion", Transform::new([0.0;3],[2.0,0.0,0.0,0.0]).validate("t").is_err(), "|q| != 1 rejected".into());
    push("reject_impossible_inertia", validate_inertia(&[[1.0,0.0,0.0],[0.0,1.0,0.0],[0.0,0.0,5.0]], 1e-9).is_err(), "triangle inequality enforced".into());
    push("reject_invalid_geometry", Shape::Sphere{radius:-1.0}.validate("s").is_err(), "negative radius rejected".into());
    // Coordinate frame hierarchy.
    let mut parents = HashMap::new(); let mut locals = HashMap::new();
    parents.insert("world".to_string(), None); locals.insert("world".to_string(), Transform::identity());
    parents.insert("arm".to_string(), Some("world".to_string()));
    locals.insert("arm".to_string(), Transform::new([2.0,0.0,0.0], Quat::from_axis_angle(Vec3::new(0.0,0.0,1.0), std::f64::consts::FRAC_PI_2).unwrap().into_array()));
    parents.insert("tip".to_string(), Some("arm".to_string())); locals.insert("tip".to_string(), Transform::new([1.0,0.0,0.0],[1.0,0.0,0.0,0.0]));
    let resolved = spatial_ir::geom::resolve_world_transforms(&parents, &locals).unwrap();
    let tip = resolved.get("tip").unwrap();
    push("frame_hierarchy_rotation_translation", tip.apply_point(Vec3::ZERO).distance(Vec3::new(2.0,1.0,0.0)) < 1e-9, format!("tip at {:?}", tip.translation));
    let mut cyc_parents = HashMap::new(); let mut cyc_locals = HashMap::new();
    cyc_parents.insert("a".to_string(), Some("b".to_string())); cyc_parents.insert("b".to_string(), Some("a".to_string()));
    cyc_locals.insert("a".to_string(), Transform::identity()); cyc_locals.insert("b".to_string(), Transform::identity());
    push("reject_frame_cycle", spatial_ir::geom::resolve_world_transforms(&cyc_parents, &cyc_locals).is_err(), "frame cycle rejected".into());
    // Spatial relationships.
    let pos = HashMap::new();
    let (w, r) = rel_world("above", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.0,0.0,2.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.0,0.0,0.0])], |r| { r.clearance = Some(Quantity::known(0.5,"m",ProvenanceKind::Modeled)); });
    push("relation_above", evaluate_relationship(&w, &r, &pos).unwrap().holds, "a above b with clearance".into());
    let (w, r) = rel_world("below", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.0,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.0,0.0,2.0])], |_| {});
    push("relation_below", evaluate_relationship(&w, &r, &pos).unwrap().holds, "a below b".into());
    let (w, r) = rel_world("inside", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,0.0,0.0]), entity("b", EntityKind::Region, Shape::Sphere{radius:1.0}, [0.0,0.0,0.0])], |_| {});
    push("relation_inside", evaluate_relationship(&w, &r, &pos).unwrap().holds, "sphere inside larger sphere".into());
    let (w, r) = rel_world("outside", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [2.0,0.0,0.0]), entity("b", EntityKind::Region, Shape::Sphere{radius:1.0}, [0.0,0.0,0.0])], |_| {});
    push("relation_outside", evaluate_relationship(&w, &r, &pos).unwrap().holds, "sphere outside region".into());
    let (w, r) = rel_world("near", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.5,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,0.0,0.0])], |r| { r.threshold = Some(Quantity::known(1.0,"m",ProvenanceKind::Modeled)); });
    push("relation_near", evaluate_relationship(&w, &r, &pos).unwrap().holds, "distance below threshold".into());
    let (w, r) = rel_world("far", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [3.0,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,0.0,0.0])], |r| { r.threshold = Some(Quantity::known(1.0,"m",ProvenanceKind::Modeled)); });
    push("relation_far", evaluate_relationship(&w, &r, &pos).unwrap().holds, "distance above threshold".into());
    let (w, r) = rel_world("on_top_of", vec![entity("a", EntityKind::RigidBody, Shape::Box{half_extents:[0.4,0.4,0.2]}, [0.0,0.0,0.7]), entity("b", EntityKind::RigidBody, Shape::Box{half_extents:[1.0,1.0,0.5]}, [0.0,0.0,0.0])], |_| {});
    push("relation_on_top_of", evaluate_relationship(&w, &r, &pos).unwrap().holds, "box resting on box".into());
    let (w, r) = rel_world("attached_to", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.35,0.0,0.0])], |_| {});
    push("relation_attached_to", evaluate_relationship(&w, &r, &pos).unwrap().holds, "surfaces within contact tolerance".into());
    let (w, r) = rel_world("intersecting", vec![entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.0,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.5}, [0.8,0.0,0.0])], |_| {});
    push("relation_intersecting", evaluate_relationship(&w, &r, &pos).unwrap().holds, "bounding spheres overlap".into());
    let mut ea = entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,0.0,0.0]);
    ea.orientation = Some(QuatQuantity { value: Some(Quat::from_axis_angle(Vec3::new(0.0,0.0,1.0), std::f64::consts::FRAC_PI_2).unwrap().into_array()), provenance: ProvenanceKind::Modeled, uncertainty: None, note: None });
    let (w, r) = rel_world("facing", vec![ea, entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.2}, [0.0,2.0,0.0])], |_| {});
    push("relation_facing", evaluate_relationship(&w, &r, &pos).unwrap().holds, "oriented entity faces target".into());
    let (w, r) = rel_world("between", vec![entity("a", EntityKind::RigidBody, Shape::Point, [0.0,0.0,0.0]), entity("b", EntityKind::RigidBody, Shape::Point, [0.5,0.0,0.0]), entity("c", EntityKind::RigidBody, Shape::Point, [1.0,0.0,0.0])], |_| {});
    push("relation_between", evaluate_relationship(&w, &r, &pos).unwrap().holds, "collinear middle point".into());
    // Constraint & stale certificate & missing information.
    let mut w = base_world();
    let mut a = entity("a", EntityKind::RigidBody, Shape::Sphere{radius:0.1}, [0.0,0.0,0.0]);
    let mut b = entity("b", EntityKind::RigidBody, Shape::Sphere{radius:0.1}, [1.0,0.0,0.0]);
    a.linear_velocity = Some(VecQuantity{value:Some([0.0;3]),unit:"m/s".into(),provenance:ProvenanceKind::Modeled,uncertainty:None,note:None});
    b.linear_velocity = Some(VecQuantity{value:Some([0.0;3]),unit:"m/s".into(),provenance:ProvenanceKind::Modeled,uncertainty:None,note:None});
    a.mass = Some(Quantity::unknown("kg")); // unknown must remain unknown
    w.entities = vec![a, b];
    w.constraints.push(ConstraintSpec{ id:"rod".into(), kind:ConstraintKind::JointDistance, entity_a:Some("a".into()), entity_b:Some("b".into()), distance:Some(Quantity::known(0.5,"m",ProvenanceKind::Modeled)), tolerance:0.01, hard:true, active:true, ..Default::default() });
    let issues = validate_world(&w, false).unwrap_or_default();
    let missing = missing_information(&w);
    push("unknown_mass_not_invented", missing.iter().any(|m| m.contains("mass unknown")), "unknown mass reported".into());
    push("unknown_state_refused", AgentEnv::from_world(w.clone(), &SimOptions::default()).is_err(), "core engine refuses unknown initial state/mass".into());
    // Stale certificate.
    let mut m = Mechanism { id:"learned_g".into(), version:"1.0.0".into(), family:"gravity".into(), kind:MechanismKind::Ode, description:None, target:None, parameters:vec![], inputs:vec![], outputs:vec![], bindings:Default::default(), derivatives:Default::default(), force:None, expression:None, equations:Default::default(), guard:None, effects:vec![], priority:0, method:None, supported_methods:vec![], applicability:Default::default(), evidence:vec![EvidenceRef{id:"e1".into(),kind:"test".into(),description:None,uri:None}], limitations:vec!["synthetic".into()], validation_scope: ValidationScope{validated_against:vec!["analytic".into()], evidence_ids:vec!["e1".into()], ..Default::default()}, uncertainty:None, enabled:true, backend_owned:false, provenance:ProvenanceKind::Learned };
    let fp = mechanism_fingerprint(&m);
    m.validation_scope.certificate = Some(Certificate{ id:"cert1".into(), mechanism_id:"learned_g".into(), mechanism_version:"1.0.0".into(), mechanism_fingerprint:fp.clone(), evidence_ids:vec!["e1".into()], validated_against:vec!["analytic".into()], max_observed_error:Some(1e-6), issued_by:"test".into(), algorithm_version:"1".into() });
    let mut w2 = base_world(); w2.state.scalars.push(ScalarState{name:"y".into(),unit:"m".into(),initial:Some(0.0),provenance:ProvenanceKind::Modeled,uncertainty:None,description:None,bounds:None});
    // invalid derivative target for compile? Use algebraic mechanism instead to test cert only without needing deriv target.
    m.kind = MechanismKind::Algebraic; m.derivatives.clear(); m.equations.insert("y".into(),"const(0, \"m\")".into()); m.validation_scope.certificate.as_mut().unwrap().mechanism_fingerprint = mechanism_fingerprint(&m);
    w2.mechanisms.push(m.clone());
    let ok_before = validate_world(&w2, false).map(|is| !is.iter().any(|i| i.code == "stale_certificate")).unwrap_or(false);
    w2.mechanisms[0].version = "1.0.1".into();
    let stale = validate_world(&w2, false).map(|is| is.iter().any(|i| i.code == "stale_certificate")).unwrap_or(false);
    push("certificate_binding_and_staleness", ok_before && stale, "valid certificate accepted; changed mechanism version flagged stale".into());
    // Dimensional rejection in a world mechanism.
    let mut wd = base_world();
    wd.state.scalars.push(ScalarState{name:"x".into(),unit:"m".into(),initial:Some(0.0),provenance:ProvenanceKind::Modeled,uncertainty:None,description:None,bounds:None});
    wd.state.scalars.push(ScalarState{name:"v".into(),unit:"m/s".into(),initial:Some(1.0),provenance:ProvenanceKind::Modeled,uncertainty:None,description:None,bounds:None});
    wd.parameters.push(Parameter{name:"m".into(),value:Some(1.0),unit:"kg".into(),provenance:ProvenanceKind::Modeled,uncertainty:None,min:None,max:None,description:None,source:None});
    wd.mechanisms.push(Mechanism{ id:"bad".into(), version:"1".into(), family:"bad".into(), kind:MechanismKind::Ode, description:None, target:None, parameters:vec![], inputs:vec![], outputs:vec![], bindings:Default::default(), derivatives: [("x".to_string(), "v + m".to_string())].into_iter().collect(), force:None, expression:None, equations:Default::default(), guard:None, effects:vec![], priority:0, method:None, supported_methods:vec![], applicability:Default::default(), evidence:vec![], limitations:vec!["bad".into()], validation_scope:Default::default(), uncertainty:None, enabled:true, backend_owned:false, provenance:ProvenanceKind::Modeled });
    let dim_reject = validate_world(&wd, false).map(|is| is.iter().any(|i| i.code == "dimension_mismatch" || (i.code == "expression_error" && i.message.to_lowercase().contains("dimension")))).unwrap_or(false);
    push("mechanism_dimensional_rejection", dim_reject, "velocity+mass derivative rejected".into());

    let passed = checks.iter().filter(|c| c["pass"].as_bool().unwrap_or(false)).count();
    let out = json!({"suite": "spatial_representation_and_relations", "passed": passed, "total": checks.len(), "checks": checks});
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
}
