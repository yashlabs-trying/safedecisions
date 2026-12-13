use crate::{EngineError, Result};
use serde::{Deserialize, Serialize};

/// A scalar runtime value. Entity and enum references are represented as
/// bounded integers (the object's canonical index), which keeps the executor
/// cache-friendly and allocation-free per value.
/// Read-only slot access shared by contiguous (`[Value]`) and chunked
/// copy-on-write (`State`) representations.
pub trait ReadSlot {
    fn read(&self, i: usize) -> Option<Value>;
}

impl ReadSlot for [Value] {
    fn read(&self, i: usize) -> Option<Value> {
        self.get(i).copied()
    }
}

impl ReadSlot for Vec<Value> {
    fn read(&self, i: usize) -> Option<Value> {
        self.get(i).copied()
    }
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(untagged)]
pub enum Value {
    Bool(bool),
    Int(i64),
    Real(f64),
}

impl Value {
    pub fn real(x: f64) -> Result<Value> {
        if !x.is_finite() {
            return Err(EngineError::Eval("non-finite state value".into()));
        }
        // normalize -0.0 so that hashing/equality are well-defined
        Ok(Value::Real(if x == 0.0 { 0.0 } else { x }))
    }

    pub fn as_bool(&self) -> Result<bool> {
        match self {
            Value::Bool(b) => Ok(*b),
            other => Err(EngineError::Type(format!("expected bool, got {other:?}"))),
        }
    }

    pub fn as_int(&self) -> Result<i64> {
        match self {
            Value::Int(i) => Ok(*i),
            Value::Bool(b) => Ok(*b as i64),
            Value::Real(r) if r.fract() == 0.0 && *r >= i64::MIN as f64 && *r < -(i64::MIN as f64) => Ok(*r as i64),
            other => Err(EngineError::Type(format!("expected integer, got {other:?}"))),
        }
    }

    pub fn as_f64(&self) -> Result<f64> {
        match self {
            Value::Int(i) if (*i as f64) as i128 == *i as i128 => Ok(*i as f64),
            Value::Int(_) => Err(EngineError::Overflow("inexact integer to real conversion".into())),
            Value::Bool(b) => Ok(*b as i64 as f64),
            Value::Real(r) => Ok(*r),
        }
    }

    pub fn is_numeric(&self) -> bool {
        matches!(self, Value::Int(_) | Value::Real(_))
    }

    pub fn truthy(&self) -> Result<bool> {
        self.as_bool()
    }

    /// Deterministic key used for canonical state hashing.
    pub fn key(&self) -> u64 {
        match self {
            Value::Bool(b) => 0x9E37_79B9_7F4A_7C15 ^ (*b as u64),
            Value::Int(i) => 0xC2B2_AE3D_27D4_EB4F ^ (*i as u64).wrapping_mul(0xD6E8_FEB8_6659_FD93),
            Value::Real(r) => 0x1656_67B1_9E37_79F9 ^ r.to_bits().wrapping_mul(0xD6E8_FEB8_6659_FD93),
        }
    }
}

impl PartialEq for Value {
    fn eq(&self, other: &Self) -> bool {
        match (self, other) {
            (Value::Bool(a), Value::Bool(b)) => a == b,
            (Value::Int(a), Value::Int(b)) => a == b,
            (Value::Real(a), Value::Real(b)) => a.to_bits() == b.to_bits(),
            // numeric cross-type equality is intentional for expressions, but
            // state identity uses `same_type_eq` to avoid 1 == 1.0 ambiguities.
            (Value::Int(a), Value::Real(b)) | (Value::Real(b), Value::Int(a)) => {
                Value::Real(*b).as_int().ok() == Some(*a)
            }
            _ => false,
        }
    }
}

impl Value {
    /// Exact state-identity equality: representation-sensitive.
    pub fn identical(&self, other: &Value) -> bool {
        std::mem::discriminant(self) == std::mem::discriminant(other) && self == other
    }
}

impl std::fmt::Display for Value {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Value::Bool(b) => write!(f, "{b}"),
            Value::Int(i) => write!(f, "{i}"),
            Value::Real(r) => {
                if r.fract() == 0.0 && r.abs() < 1e15 {
                    write!(f, "{r:.1}")
                } else {
                    write!(f, "{r}")
                }
            }
        }
    }
}

// --- checked arithmetic helpers -------------------------------------------------

pub fn add(a: Value, b: Value) -> Result<Value> {
    match (a, b) {
        (Value::Int(x), Value::Int(y)) => x
            .checked_add(y)
            .map(Value::Int)
            .ok_or_else(|| EngineError::Overflow(format!("{x} + {y}"))),
        (x, y) => Value::real(x.as_f64()? + y.as_f64()?),
    }
}

pub fn sub(a: Value, b: Value) -> Result<Value> {
    match (a, b) {
        (Value::Int(x), Value::Int(y)) => x
            .checked_sub(y)
            .map(Value::Int)
            .ok_or_else(|| EngineError::Overflow(format!("{x} - {y}"))),
        (x, y) => Value::real(x.as_f64()? - y.as_f64()?),
    }
}

pub fn mul(a: Value, b: Value) -> Result<Value> {
    match (a, b) {
        (Value::Int(x), Value::Int(y)) => x
            .checked_mul(y)
            .map(Value::Int)
            .ok_or_else(|| EngineError::Overflow(format!("{x} * {y}"))),
        (x, y) => Value::real(x.as_f64()? * y.as_f64()?),
    }
}

pub fn div(a: Value, b: Value) -> Result<Value> {
    let y = b.as_f64()?;
    if y == 0.0 {
        return Err(EngineError::DivisionByZero(format!("{a} / {b}")));
    }
    Value::real(a.as_f64()? / y)
}

pub fn int_div(a: Value, b: Value) -> Result<Value> {
    let x = a.as_int()?;
    let y = b.as_int()?;
    if y == 0 {
        return Err(EngineError::DivisionByZero(format!("{x} div {y}")));
    }
    x.checked_div_euclid(y).map(Value::Int).ok_or_else(|| EngineError::Overflow("integer div".into()))
}

pub fn int_mod(a: Value, b: Value) -> Result<Value> {
    let x = a.as_int()?;
    let y = b.as_int()?;
    if y == 0 {
        return Err(EngineError::DivisionByZero(format!("{x} % {y}")));
    }
    x.checked_rem_euclid(y).map(Value::Int).ok_or_else(|| EngineError::Overflow("integer rem".into()))
}

pub fn neg(a: Value) -> Result<Value> {
    match a {
        Value::Int(x) => x
            .checked_neg()
            .map(Value::Int)
            .ok_or_else(|| EngineError::Overflow(format!("-{x}"))),
        Value::Real(x) => Value::real(-x),
        Value::Bool(_) => Err(EngineError::Type("cannot negate bool".into())),
    }
}

pub fn pow(a: Value, b: Value) -> Result<Value> {
    Value::real(a.as_f64()?.powf(b.as_f64()?))
}
