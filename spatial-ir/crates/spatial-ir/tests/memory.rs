use spatial_ir::*;
use spatial_ir::model::*;
use spatial_ir::memory::ParameterCacheEntry;
use std::collections::BTreeMap;

fn validated_mechanism() -> Mechanism {
    let mut m = Mechanism {
        id: "spring_hooke".into(), version: "1.0.0".into(), family: "spring".into(), kind: MechanismKind::Ode,
        description: Some("Hooke spring: v' = -(k/m) x".into()), target: None, parameters: vec![
            Parameter { name: "k".into(), value: Some(10.0), unit: "N/m".into(), provenance: ProvenanceKind::Learned, uncertainty: None, min: Some(0.0), max: Some(1000.0), description: None, source: None },
            Parameter { name: "m".into(), value: Some(1.0), unit: "kg".into(), provenance: ProvenanceKind::Modeled, uncertainty: None, min: Some(0.001), max: None, description: None, source: None },
        ], inputs: vec![], outputs: vec![], bindings: BTreeMap::new(),
        derivatives: [("x".to_string(), "v".to_string()), ("v".to_string(), "-(k*x)/m".to_string())].into_iter().collect(),
        force: None, expression: None, equations: BTreeMap::new(), guard: None, effects: vec![], priority: 0, method: None,
        supported_methods: vec!["rk4".into()], applicability: Default::default(),
        evidence: vec![EvidenceRef { id: "heldout_1".into(), kind: "trajectory".into(), description: None, uri: None }],
        limitations: vec!["small displacements only".into()],
        validation_scope: ValidationScope { validated_against: vec!["analytic harmonic oscillator".into()], evidence_ids: vec!["heldout_1".into()], horizon_s: Some(10.0), ..Default::default() },
        uncertainty: None, enabled: true, backend_owned: false, provenance: ProvenanceKind::Learned,
    };
    let fp = mechanism_fingerprint(&m);
    m.validation_scope.certificate = Some(Certificate { id: "cert-1".into(), mechanism_id: m.id.clone(), mechanism_version: m.version.clone(), mechanism_fingerprint: fp, evidence_ids: vec!["heldout_1".into()], validated_against: vec!["analytic harmonic oscillator".into()], max_observed_error: Some(1e-6), issued_by: "independent-test-suite".into(), algorithm_version: "1".into() });
    m
}

#[test]
fn promotion_requires_certificate_and_evidence() {
    let mut mem = PermanentMemory::new();
    let mut bad = validated_mechanism();
    bad.validation_scope.certificate = None;
    assert!(mem.promote(bad, None, None).is_err());
    let mut bad2 = validated_mechanism();
    bad2.limitations.clear();
    assert!(mem.promote(bad2, None, None).is_err());
    let skey = mem.promote(validated_mechanism(), Some(250), Some(1e-5)).expect("promote validated");
    assert!(skey.starts_with("struct:fnv1a64:"));
    assert!(mem.lookup_by_structure(&skey).is_some());
}

#[test]
fn parameter_cache_and_counterexample_invalidation() {
    let mut mem = PermanentMemory::new();
    let skey = mem.promote(validated_mechanism(), Some(250), Some(1e-5)).unwrap();
    mem.cache_parameters(&skey, ParameterCacheEntry { environment_signature: "env:k=7,m=1".into(), parameters: [("k".into(), 7.0), ("m".into(), 1.0)].into_iter().collect(), parameters_in_declared_units: true, observations_used: 100, experimental_trajectories: 3, heldout_error: Some(0.002), evidence_ids: vec!["heldout_1".into()], validated: true }).unwrap();
    let hit = mem.cached_parameters(&skey, "env:k=7,m=1").expect("cache hit");
    assert!((hit.parameters["k"] - 7.0).abs() < 1e-12);
    assert!(mem.cached_parameters(&skey, "env:unseen").is_none());
    mem.challenge("spring_hooke", "counterexample-1");
    assert!(mem.lookup_by_structure(&skey).is_none(), "challenged mechanism must not be auto-reused");
    assert_eq!(mem.mechanisms[0].status, "challenged");
}

#[test]
fn stale_certificate_and_version_deprecation() {
    let mut mem = PermanentMemory::new();
    mem.promote(validated_mechanism(), None, None).unwrap();
    let mut v2 = validated_mechanism();
    v2.version = "1.0.1".into();
    let fp2 = mechanism_fingerprint(&v2);
    v2.validation_scope.certificate.as_mut().unwrap().mechanism_version = "1.0.1".into();
    v2.validation_scope.certificate.as_mut().unwrap().mechanism_fingerprint = fp2;
    mem.promote(v2, None, None).unwrap();
    assert_eq!(mem.mechanisms.iter().filter(|r| r.mechanism.id == "spring_hooke" && r.status == "deprecated").count(), 1);
    assert!(mem.stale_certificates().is_empty());
    // Corrupt content after certification -> fingerprint mismatch, stale certificate detected.
    mem.mechanisms[1].mechanism.parameters[0].value = Some(999.0);
    assert!(!mem.stale_certificates().is_empty());
}

#[test]
fn world_state_is_separate_from_mechanism_memory_and_persists() {
    let mut store = MemoryStore::new();
    let skey = store.permanent.promote(validated_mechanism(), None, None).unwrap();
    assert!(store.permanent.lookup_by_structure(&skey).is_some());
    let state = SimState { time: 1.25, scalars: [("x".into(), 0.5), ("v".into(), -0.2)].into_iter().collect(), discrete: BTreeMap::new(), controls: BTreeMap::new(), entity_pos: BTreeMap::new(), entity_vel: BTreeMap::new(), entity_extra_force: BTreeMap::new(), rng_state: 7 };
    store.world_states.save_state("demo_world", "0.1.0", "internal", &state);
    assert_eq!(store.permanent.mechanisms.len(), 1);
    assert_eq!(store.world_states.worlds.len(), 1);
    let path = std::env::temp_dir().join(format!("spatial_ir_memory_test_{}.json", std::process::id()));
    store.save_to_json(path.to_str().unwrap()).unwrap();
    let loaded = MemoryStore::load_from_json(path.to_str().unwrap()).unwrap();
    assert_eq!(loaded.permanent.mechanisms.len(), 1);
    let s = loaded.world_states.load_state("demo_world").unwrap();
    assert!((s.scalars["x"] - 0.5).abs() < 1e-12);
    assert!((s.time - 1.25).abs() < 1e-12);
    let _ = std::fs::remove_file(path);
}
