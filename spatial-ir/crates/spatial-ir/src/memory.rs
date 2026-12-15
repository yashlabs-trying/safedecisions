use crate::error::{Result, SpatialError};
use crate::integrate::SimState;
use crate::model::{mechanism_fingerprint, Mechanism, Parameter, ProvenanceKind};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const MEMORY_SCHEMA_VERSION: &str = "0.1.0";

/// Structural key: identifies a mechanism family + equation structure with
/// parameter values removed, so fitted parameters can be cached separately.
pub fn structural_key(m: &Mechanism) -> String {
    let mut clone = m.clone();
    for p in &mut clone.parameters { p.value = None; p.provenance = ProvenanceKind::Unknown; }
    clone.validation_scope.certificate = None;
    clone.id = String::new();
    let canonical = serde_json::to_string(&(
        &clone.family, &clone.kind, &clone.inputs, &clone.outputs, &clone.derivatives,
        &clone.force, &clone.expression, &clone.equations, &clone.guard, &clone.effects,
        clone.parameters.iter().map(|p| (&p.name, &p.unit)).collect::<Vec<_>>(),
    )).unwrap_or_default();
    let mut h: u64 = 0xcbf29ce484222325;
    for b in canonical.as_bytes() { h ^= *b as u64; h = h.wrapping_mul(0x100000001b3); }
    format!("struct:fnv1a64:{h:016x}")
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParameterCacheEntry {
    pub environment_signature: String,
    pub parameters: BTreeMap<String, f64>,
    pub parameters_in_declared_units: bool,
    pub observations_used: usize,
    pub experimental_trajectories: usize,
    pub heldout_error: Option<f64>,
    pub evidence_ids: Vec<String>,
    pub validated: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MechanismRecord {
    pub mechanism: Mechanism,
    pub structural_key: String,
    pub fingerprint: String,
    pub status: String, // "validated" | "challenged" | "deprecated"
    pub evidence_ids: Vec<String>,
    pub dependencies: Vec<String>,
    pub observations_required: Option<usize>,
    pub heldout_error: Option<f64>,
    pub reuse_count: usize,
    pub challenged_by: Vec<String>,
    pub parameter_cache: Vec<ParameterCacheEntry>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct PermanentMemory {
    pub schema_version: String,
    pub mechanisms: Vec<MechanismRecord>,
}

impl PermanentMemory {
    pub fn new() -> Self { PermanentMemory { schema_version: MEMORY_SCHEMA_VERSION.into(), mechanisms: Vec::new() } }

    /// Promote a mechanism only after independent validation. Requires a matching
    /// validation certificate with non-empty evidence and at least one limitation.
    pub fn promote(&mut self, m: Mechanism, observations_required: Option<usize>, heldout_error: Option<f64>) -> Result<String> {
        let fp = mechanism_fingerprint(&m);
        let cert = m.validation_scope.certificate.as_ref().ok_or_else(|| SpatialError::Validation(format!("cannot promote {}: missing validation certificate", m.id)))?;
        if cert.mechanism_id != m.id || cert.mechanism_version != m.version || cert.mechanism_fingerprint != fp {
            return Err(SpatialError::StaleCertificate(format!("{}: certificate does not match current mechanism", m.id)));
        }
        if cert.evidence_ids.is_empty() || m.validation_scope.validated_against.is_empty() {
            return Err(SpatialError::Validation(format!("cannot promote {}: independent validation evidence required", m.id)));
        }
        if m.limitations.is_empty() {
            return Err(SpatialError::Validation(format!("cannot promote {}: known limitations must be documented", m.id)));
        }
        let skey = structural_key(&m);
        let record = MechanismRecord {
            mechanism: m.clone(), structural_key: skey.clone(), fingerprint: fp, status: "validated".into(),
            evidence_ids: cert.evidence_ids.clone(), dependencies: Vec::new(),
            observations_required, heldout_error, reuse_count: 0, challenged_by: Vec::new(), parameter_cache: Vec::new(),
        };
        // New version of an existing id: keep old versions in memory, mark superseded versions deprecated.
        for existing in &mut self.mechanisms {
            if existing.mechanism.id == m.id && existing.mechanism.version != m.version && existing.status == "validated" {
                existing.status = "deprecated".into();
            }
        }
        self.mechanisms.push(record);
        Ok(skey)
    }

    pub fn lookup_by_structure(&mut self, skey: &str) -> Option<&mut MechanismRecord> {
        self.mechanisms.iter_mut().find(|r| r.structural_key == skey && r.status == "validated")
    }

    pub fn cache_parameters(&mut self, skey: &str, entry: ParameterCacheEntry) -> Result<()> {
        let rec = self.mechanisms.iter_mut().find(|r| r.structural_key == skey && r.status == "validated")
            .ok_or_else(|| SpatialError::Validation(format!("no validated mechanism for structure {skey}")))?;
        rec.parameter_cache.retain(|e| e.environment_signature != entry.environment_signature);
        rec.parameter_cache.push(entry);
        Ok(())
    }

    /// Return cached parameters for an environment signature if validated.
    pub fn cached_parameters(&mut self, skey: &str, env_signature: &str) -> Option<ParameterCacheEntry> {
        let rec = self.mechanisms.iter_mut().find(|r| r.structural_key == skey && r.status == "validated")?;
        let entry = rec.parameter_cache.iter().find(|e| e.environment_signature == env_signature && e.validated).cloned()?;
        rec.reuse_count += 1;
        Some(entry)
    }

    /// Record a counterexample; the mechanism becomes challenged and is no longer
    /// auto-reused until revalidated.
    pub fn challenge(&mut self, mechanism_id: &str, counterexample_id: &str) {
        for rec in &mut self.mechanisms {
            if rec.mechanism.id == mechanism_id && rec.status == "validated" {
                rec.status = "challenged".into();
                rec.challenged_by.push(counterexample_id.to_string());
            }
        }
    }

    /// Check all stored certificates against their mechanism fingerprints.
    pub fn stale_certificates(&self) -> Vec<String> {
        let mut out = Vec::new();
        for rec in &self.mechanisms {
            let fp = mechanism_fingerprint(&rec.mechanism);
            if rec.fingerprint != fp {
                out.push(format!("{}: stored record fingerprint does not match mechanism content", rec.mechanism.id));
            }
            if let Some(cert) = &rec.mechanism.validation_scope.certificate {
                if cert.mechanism_fingerprint != fp || cert.mechanism_version != rec.mechanism.version {
                    out.push(format!("{}: certificate {} is stale", rec.mechanism.id, cert.id));
                }
            } else {
                out.push(format!("{}: missing certificate", rec.mechanism.id));
            }
        }
        out
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ObservationRecord {
    pub id: String,
    pub environment_signature: String,
    pub timestamp: f64,
    pub values: BTreeMap<String, f64>,
    pub units: BTreeMap<String, String>,
    pub synthetic: bool,
    pub source: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Explanation {
    pub id: String,
    pub target: String,
    pub hypothesis: String,
    pub parameters: BTreeMap<String, f64>,
    pub score: Option<f64>,
    pub evidence_ids: Vec<String>,
    pub status: String, // "candidate" | "supported" | "refuted"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Counterexample {
    pub id: String,
    pub mechanism_id: String,
    pub mechanism_fingerprint: String,
    pub experiment: String,
    pub predicted: f64,
    pub observed: f64,
    pub discrepancy: f64,
    pub timestamp: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct AdaptiveMemory {
    pub schema_version: String,
    pub observations: Vec<ObservationRecord>,
    pub unknown_mechanisms: Vec<String>,
    pub competing_explanations: Vec<Explanation>,
    pub counterexamples: Vec<Counterexample>,
    pub unresolved_parameters: Vec<Parameter>,
    pub environment_exceptions: Vec<String>,
}

impl AdaptiveMemory {
    pub fn new() -> Self { AdaptiveMemory { schema_version: MEMORY_SCHEMA_VERSION.into(), ..Default::default() } }
}

/// Persistent world state stored separately from learned knowledge.
#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct WorldStateStore {
    pub schema_version: String,
    pub worlds: BTreeMap<String, WorldStateRecord>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WorldStateRecord {
    pub world_name: String,
    pub ir_version: String,
    pub saved_at: f64,
    pub state: SimState,
    pub reality_assisted_corrections: Vec<String>,
    pub backend: String,
}

impl WorldStateStore {
    pub fn save_state(&mut self, world_name: &str, ir_version: &str, backend: &str, state: &SimState) {
        self.schema_version = MEMORY_SCHEMA_VERSION.into();
        self.worlds.insert(world_name.to_string(), WorldStateRecord {
            world_name: world_name.to_string(), ir_version: ir_version.to_string(), saved_at: state.time,
            state: state.clone(), reality_assisted_corrections: Vec::new(), backend: backend.to_string(),
        });
    }
    pub fn load_state(&self, world_name: &str) -> Option<&SimState> { self.worlds.get(world_name).map(|r| &r.state) }
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct MemoryStore {
    pub permanent: PermanentMemory,
    pub adaptive: AdaptiveMemory,
    pub world_states: WorldStateStore,
}

impl MemoryStore {
    pub fn new() -> Self { MemoryStore { permanent: PermanentMemory::new(), adaptive: AdaptiveMemory::new(), world_states: WorldStateStore { schema_version: MEMORY_SCHEMA_VERSION.into(), worlds: BTreeMap::new() } } }
    pub fn save_to_json(&self, path: &str) -> Result<()> {
        let s = serde_json::to_string_pretty(self).map_err(|e| SpatialError::Io(e.to_string()))?;
        std::fs::write(path, s).map_err(|e| SpatialError::Io(e.to_string()))
    }
    pub fn load_from_json(path: &str) -> Result<MemoryStore> {
        let s = std::fs::read_to_string(path).map_err(|e| SpatialError::Io(e.to_string()))?;
        serde_json::from_str(&s).map_err(|e| SpatialError::Schema(e.to_string()))
    }
}
