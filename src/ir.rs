use crate::{EngineError, Result, Value};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

fn unique_map<'de, D, T>(de: D) -> std::result::Result<BTreeMap<String, T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    use serde::de::{Error, MapAccess, Visitor};
    struct Unique<T>(std::marker::PhantomData<T>);
    impl<'de, T: Deserialize<'de>> Visitor<'de> for Unique<T> {
        type Value = BTreeMap<String, T>;
        fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
            f.write_str("unique identifiers")
        }
        fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> std::result::Result<Self::Value, A::Error> {
            let mut result = BTreeMap::new();
            while let Some((k, v)) = map.next_entry()? {
                if result.insert(k, v).is_some() {
                    return Err(A::Error::custom("duplicate identifier"));
                }
            }
            Ok(result)
        }
    }
    de.deserialize_map(Unique(std::marker::PhantomData))
}

fn default_discount() -> f64 {
    1.0
}
fn default_cost() -> f64 {
    1.0
}

/// Declarative, versioned Graph IR source schema. This is deliberately a small
/// data format, not a programming language: every construct has explicit,
/// documented transition semantics (see reports/TRANSITION_SEMANTICS.md).
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DomainSpec {
    pub name: String,
    #[serde(default)]
    pub version: Option<u32>,
    // Metadata carried by the historical task generator.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub category: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub schema_version: Option<u32>,
    #[serde(default)]
    pub description: Option<String>,
    /// Entity types and their finite object domain.
    #[serde(default, deserialize_with = "unique_map")]
    pub types: BTreeMap<String, Vec<String>>,
    /// Enumeration types (lowered to bounded integers).
    #[serde(default, deserialize_with = "unique_map")]
    pub enums: BTreeMap<String, Vec<String>>,
    /// Global constants referenced by expressions.
    #[serde(default, deserialize_with = "unique_map")]
    pub constants: BTreeMap<String, serde_json::Value>,
    pub variables: Vec<VarSpec>,
    #[serde(default)]
    pub actions: Vec<ActionSpec>,
    #[serde(default)]
    pub rules: Vec<RuleSpec>,
    #[serde(default)]
    pub invariants: Vec<String>,
    #[serde(default)]
    pub terminations: Vec<String>,
    #[serde(default)]
    pub goal: Option<String>,
    #[serde(default)]
    pub heuristic: Option<String>,
    #[serde(default)]
    pub reward: Option<String>,
    #[serde(default)]
    pub horizon: u32,
    #[serde(default = "default_discount")]
    pub discount: f64,
    #[serde(default)]
    pub max_ground_actions: Option<usize>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct VarSpec {
    pub name: String,
    /// "state" (mutable, writable by effects) or "derived" (recomputed by rules).
    #[serde(default)]
    pub kind: Option<String>,
    #[serde(rename = "type")]
    pub ty: String,
    /// Optional single entity axis: the variable is indexed by every object of
    /// this type. Multi-axis (relational) variables are not supported.
    #[serde(default)]
    pub entity: Option<String>,
    #[serde(default)]
    pub default: Option<serde_json::Value>,
    /// Optional initialization expression. For entity-indexed variables, a
    /// binding `?x` ranges over the entity type.
    #[serde(default)]
    pub init: Option<String>,
    #[serde(default)]
    pub min: Option<f64>,
    #[serde(default)]
    pub max: Option<f64>,
    #[serde(default)]
    pub provenance: Option<String>,
    #[serde(default)]
    pub unmodeled: bool,
    #[serde(default)]
    pub description: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ActionSpec {
    pub name: String,
    #[serde(default)]
    pub params: Vec<ParamSpec>,
    #[serde(default)]
    pub pre: Vec<String>,
    /// Permission requirements. Evaluated separately from preconditions so that
    /// verdicts can distinguish "illegal" from "unsafe".
    #[serde(default)]
    pub requires: Vec<String>,
    #[serde(default)]
    pub effects: Vec<EffectSpec>,
    #[serde(default = "default_cost")]
    pub cost: f64,
    #[serde(default)]
    pub unmodeled: bool,
    #[serde(default)]
    pub description: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ParamSpec {
    pub name: String,
    #[serde(rename = "type")]
    pub ty: String,
    /// Explicit finite domain for int/real/enum parameters.
    #[serde(default)]
    pub values: Option<Vec<serde_json::Value>>,
    #[serde(default)]
    pub min: Option<i64>,
    #[serde(default)]
    pub max: Option<i64>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EffectSpec {
    pub target: String,
    /// Index expression for entity-indexed targets, e.g. "?s" or "api".
    #[serde(default)]
    pub index: Option<String>,
    pub value: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RuleSpec {
    pub target: String,
    /// When present, the rule is evaluated once per object of this entity type
    /// with `?x` bound to that object. The target variable must be indexed by
    /// the same type.
    #[serde(default)]
    pub foreach: Option<String>,
    pub expr: String,
    #[serde(default)]
    pub provenance: Option<String>,
    #[serde(default)]
    pub unmodeled: bool,
}

pub fn json_to_value(v: &serde_json::Value) -> Result<Value> {
    match v {
        serde_json::Value::Bool(b) => Ok(Value::Bool(*b)),
        serde_json::Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                Ok(Value::Int(i))
            } else if let Some(f) = n.as_f64() {
                Value::real(f)
            } else {
                Err(EngineError::Parse(format!("invalid number constant {n}")))
            }
        }
        other => Err(EngineError::Parse(format!(
            "unsupported constant {other} (only bool/int/real constants are supported)"
        ))),
    }
}

impl DomainSpec {
    pub fn from_json_str(s: &str) -> Result<DomainSpec> {
        if s.len() > 128 * 1024 * 1024 {
            return Err(EngineError::Unsupported("resource limit: input".into()));
        }
        serde_json::from_str(s).map_err(|e| EngineError::Parse(e.to_string()))
    }

    pub fn load(path: &std::path::Path) -> Result<DomainSpec> {
        use std::io::Read;
        let mut text = String::new();
        std::fs::File::open(path)
            .and_then(|f| f.take(128 * 1024 * 1024 + 1).read_to_string(&mut text))
            .map_err(|e| EngineError::Io(format!("{}: {e}", path.display())))?;
        Self::from_json_str(&text)
    }
}
