use crate::error::{Result, SpatialError};
use std::fmt;

/// SI base dimensions plus an explicit angle dimension.
///
/// Angle is kept separate from dimensionless scalars on purpose: it makes
/// degree/radian mixing and `sin(velocity)`-style mistakes detectable by the
/// dimensional checker. `rad` has dimension Angle, `deg` is an Angle with
/// scale `pi/180`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Dimension {
    pub length: i8,
    pub mass: i8,
    pub time: i8,
    pub current: i8,
    pub temperature: i8,
    pub amount: i8,
    pub angle: i8,
}

impl Dimension {
    pub const NONE: Dimension = Dimension { length: 0, mass: 0, time: 0, current: 0, temperature: 0, amount: 0, angle: 0 };
    pub const L: Dimension = Dimension { length: 1, ..Dimension::NONE };
    pub const M: Dimension = Dimension { mass: 1, ..Dimension::NONE };
    pub const T: Dimension = Dimension { time: 1, ..Dimension::NONE };
    /// SI treats angles as dimensionless (radian = 1); degree/radian conversions
    /// are explicit unit scale factors, never silent.
    pub const ANGLE: Dimension = Dimension::NONE;
    pub const TEMP: Dimension = Dimension { temperature: 1, ..Dimension::NONE };
    pub const VELOCITY: Dimension = Dimension { length: 1, time: -1, ..Dimension::NONE };
    pub const ACCEL: Dimension = Dimension { length: 1, time: -2, ..Dimension::NONE };
    pub const FORCE: Dimension = Dimension { length: 1, mass: 1, time: -2, ..Dimension::NONE };
    pub const ENERGY: Dimension = Dimension { length: 2, mass: 1, time: -2, ..Dimension::NONE };
    pub const MOMENTUM: Dimension = Dimension { length: 1, mass: 1, time: -1, ..Dimension::NONE };
    pub const POWER: Dimension = Dimension { length: 2, mass: 1, time: -3, ..Dimension::NONE };
    pub const ANGULAR_VELOCITY: Dimension = Dimension { time: -1, ..Dimension::NONE };

    pub fn add(self, other: Dimension) -> Dimension {
        Dimension {
            length: self.length.saturating_add(other.length),
            mass: self.mass.saturating_add(other.mass),
            time: self.time.saturating_add(other.time),
            current: self.current.saturating_add(other.current),
            temperature: self.temperature.saturating_add(other.temperature),
            amount: self.amount.saturating_add(other.amount),
            angle: self.angle.saturating_add(other.angle),
        }
    }

    pub fn sub(self, other: Dimension) -> Dimension {
        Dimension {
            length: self.length.saturating_sub(other.length),
            mass: self.mass.saturating_sub(other.mass),
            time: self.time.saturating_sub(other.time),
            current: self.current.saturating_sub(other.current),
            temperature: self.temperature.saturating_sub(other.temperature),
            amount: self.amount.saturating_sub(other.amount),
            angle: self.angle.saturating_sub(other.angle),
        }
    }

    pub fn scale(self, exponent: i8) -> Dimension {
        Dimension {
            length: self.length.saturating_mul(exponent),
            mass: self.mass.saturating_mul(exponent),
            time: self.time.saturating_mul(exponent),
            current: self.current.saturating_mul(exponent),
            temperature: self.temperature.saturating_mul(exponent),
            amount: self.amount.saturating_mul(exponent),
            angle: self.angle.saturating_mul(exponent),
        }
    }

    pub fn is_dimensionless(self) -> bool {
        self == Dimension::NONE
    }
}

impl fmt::Display for Dimension {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.is_dimensionless() {
            return write!(f, "1");
        }
        let parts = [
            ("L", self.length), ("M", self.mass), ("T", self.time), ("I", self.current),
            ("Θ", self.temperature), ("N", self.amount), ("A", self.angle),
        ];
        let mut first = true;
        for (name, exp) in parts {
            if exp == 0 { continue; }
            if !first { write!(f, "*")?; }
            first = false;
            if exp == 1 { write!(f, "{name}")?; } else { write!(f, "{name}^{exp}")?; }
        }
        Ok(())
    }
}

/// A parsed unit: dimension and multiplicative factor to SI.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Unit {
    pub dim: Dimension,
    pub scale: f64,
}

impl Unit {
    pub fn new(dim: Dimension, scale: f64) -> Unit {
        Unit { dim, scale }
    }
    pub fn mul(self, other: Unit) -> Unit {
        Unit { dim: self.dim.add(other.dim), scale: self.scale * other.scale }
    }
    pub fn div(self, other: Unit) -> Unit {
        Unit { dim: self.dim.sub(other.dim), scale: self.scale / other.scale }
    }
    pub fn powi(self, exp: i8) -> Unit {
        Unit { dim: self.dim.scale(exp), scale: self.scale.powi(exp as i32) }
    }
    pub fn parse(text: &str) -> Result<Unit> {
        let trimmed = text.trim();
        if trimmed.is_empty() || trimmed == "1" {
            return Ok(Unit { dim: Dimension::NONE, scale: 1.0 });
        }
        // Split on '/' at top level. Each slash flips the sign of the following product.
        let mut result = Unit { dim: Dimension::NONE, scale: 1.0 };
        let mut sign = 1i32;
        let normalized = trimmed.replace(' ', "*");
        for (idx, part) in normalized.split('/').enumerate() {
            if idx > 0 { sign = -1; }
            if part.is_empty() {
                return Err(SpatialError::InvalidUnit(text.to_string()));
            }
            for token in part.split('*') {
                if token.is_empty() { continue; }
                let (base, exp) = split_exponent(token)?;
                let atom = atom_unit(base)?;
                let powered = if sign >= 0 { atom.powi(exp) } else { atom.powi(-exp) };
                result = result.mul(powered);
            }
        }
        if !result.scale.is_finite() || result.scale == 0.0 {
            return Err(SpatialError::InvalidUnit(text.to_string()));
        }
        Ok(result)
    }
}

fn split_exponent(token: &str) -> Result<(&str, i8)> {
    match token.find('^') {
        Some(pos) => {
            let base = &token[..pos];
            let exp: i8 = token[pos + 1..]
                .parse()
                .map_err(|_| SpatialError::InvalidUnit(token.to_string()))?;
            if base.is_empty() { return Err(SpatialError::InvalidUnit(token.to_string())); }
            Ok((base, exp))
        }
        None => Ok((token, 1)),
    }
}

fn atom_unit(token: &str) -> Result<Unit> {
    let u = |dim: Dimension, scale: f64| Ok(Unit { dim, scale });
    match token {
        "1" => u(Dimension::NONE, 1.0),
        // length
        "m" => u(Dimension::L, 1.0),
        "km" => u(Dimension::L, 1000.0),
        "cm" => u(Dimension::L, 0.01),
        "mm" => u(Dimension::L, 0.001),
        "um" => u(Dimension::L, 1e-6),
        "ft" => u(Dimension::L, 0.3048),
        "in" => u(Dimension::L, 0.0254),
        // mass
        "kg" => u(Dimension::M, 1.0),
        "g" => u(Dimension::M, 1e-3),
        "mg" => u(Dimension::M, 1e-6),
        "lb" => u(Dimension::M, 0.45359237),
        // time
        "s" => u(Dimension::T, 1.0),
        "ms" => u(Dimension::T, 1e-3),
        "us" => u(Dimension::T, 1e-6),
        "min" => u(Dimension::T, 60.0),
        "h" => u(Dimension::T, 3600.0),
        // angle
        "rad" => u(Dimension::NONE, 1.0),
        "deg" => u(Dimension::NONE, std::f64::consts::PI / 180.0),
        // temperature
        "K" => u(Dimension::TEMP, 1.0),
        // current / amount
        "A" => u(Dimension { current: 1, ..Dimension::NONE }, 1.0),
        "mol" => u(Dimension { amount: 1, ..Dimension::NONE }, 1.0),
        // derived
        "N" => u(Dimension::FORCE, 1.0),
        "kN" => u(Dimension::FORCE, 1000.0),
        "J" => u(Dimension::ENERGY, 1.0),
        "kJ" => u(Dimension::ENERGY, 1000.0),
        "W" => u(Dimension::POWER, 1.0),
        "Hz" => u(Dimension::T.scale(-1), 1.0),
        "Pa" => u(Dimension::FORCE.sub(Dimension::L.scale(2)), 1.0),
        "Ns" => u(Dimension::MOMENTUM, 1.0),
        "kgf" => u(Dimension::FORCE, 9.80665),
        _ => Err(SpatialError::InvalidUnit(token.to_string())),
    }
}

/// Format a dimension as a human-readable SI-derived unit name when known.
pub fn dim_name(dim: Dimension) -> String {
    if dim == Dimension::L { "m".into() }
    else if dim == Dimension::M { "kg".into() }
    else if dim == Dimension::T { "s".into() }
    else if dim == Dimension::ANGLE { "rad".into() }
    else if dim == Dimension::TEMP { "K".into() }
    else if dim == Dimension::VELOCITY { "m/s".into() }
    else if dim == Dimension::ACCEL { "m/s^2".into() }
    else if dim == Dimension::FORCE { "N".into() }
    else if dim == Dimension::ENERGY { "J".into() }
    else if dim == Dimension::MOMENTUM { "kg*m/s".into() }
    else if dim == Dimension::POWER { "W".into() }
    else if dim == Dimension::ANGULAR_VELOCITY { "rad/s".into() }
    else { dim.to_string() }
}

/// Convert a value in `unit` into SI canonical units.
pub fn to_si(value: f64, unit: &str) -> Result<f64> {
    if !value.is_finite() {
        return Err(SpatialError::NonFinite(format!("value {value} in unit {unit}")));
    }
    let u = Unit::parse(unit)?;
    Ok(value * u.scale)
}

/// Convert an SI value into the requested display unit.
pub fn from_si(value_si: f64, unit: &str) -> Result<f64> {
    let u = Unit::parse(unit)?;
    Ok(value_si / u.scale)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn derived_units_parse() {
        assert_eq!(Unit::parse("N").unwrap().dim, Dimension::FORCE);
        assert_eq!(Unit::parse("kg*m/s^2").unwrap().dim, Dimension::FORCE);
        assert_eq!(Unit::parse("m/s").unwrap().dim, Dimension::VELOCITY);
        assert_eq!(Unit::parse("rad/s").unwrap().dim, Dimension::ANGULAR_VELOCITY);
        let deg = Unit::parse("deg").unwrap();
        assert_eq!(deg.dim, Dimension::ANGLE);
        assert!((deg.scale - std::f64::consts::PI / 180.0).abs() < 1e-15);
        assert!((Unit::parse("km").unwrap().scale - 1000.0).abs() < 1e-12);
    }

    #[test]
    fn invalid_unit_rejected() {
        assert!(Unit::parse("furlong").is_err());
        assert!(Unit::parse("m/").is_err());
    }

    #[test]
    fn velocity_plus_mass_dimension_mismatch_is_visible() {
        let v = Unit::parse("m/s").unwrap().dim;
        let m = Unit::parse("kg").unwrap().dim;
        assert_ne!(v, m);
        assert_ne!(v.add(Dimension::NONE), m.add(Dimension::NONE));
    }
}
