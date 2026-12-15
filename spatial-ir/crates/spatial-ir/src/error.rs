use std::fmt;

/// All engine failures are explicit. Nothing is coerced to a default value.
#[derive(Debug, Clone, PartialEq)]
pub enum SpatialError {
    Schema(String),
    UnknownQuantity(String),
    InvalidUnit(String),
    DimensionMismatch { expected: String, found: String, context: String },
    UnknownVariable(String),
    Type(String),
    Parse(String),
    NonFinite(String),
    Validation(String),
    UnknownState(String),
    Unsupported(String),
    Numerical(String),
    Constraint(String),
    Event(String),
    Budget(String),
    Io(String),
    StaleCertificate(String),
    Backend(String),
}

impl fmt::Display for SpatialError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SpatialError::Schema(m) => write!(f, "schema error: {m}"),
            SpatialError::UnknownQuantity(m) => write!(f, "unknown quantity: {m}"),
            SpatialError::InvalidUnit(m) => write!(f, "invalid unit: {m}"),
            SpatialError::DimensionMismatch { expected, found, context } => {
                write!(f, "dimension mismatch in {context}: expected {expected}, found {found}")
            }
            SpatialError::UnknownVariable(m) => write!(f, "unknown variable: {m}"),
            SpatialError::Type(m) => write!(f, "type error: {m}"),
            SpatialError::Parse(m) => write!(f, "parse error: {m}"),
            SpatialError::NonFinite(m) => write!(f, "non-finite value: {m}"),
            SpatialError::Validation(m) => write!(f, "validation error: {m}"),
            SpatialError::UnknownState(m) => write!(f, "unknown state: {m}"),
            SpatialError::Unsupported(m) => write!(f, "unsupported: {m}"),
            SpatialError::Numerical(m) => write!(f, "numerical error: {m}"),
            SpatialError::Constraint(m) => write!(f, "constraint violation: {m}"),
            SpatialError::Event(m) => write!(f, "event error: {m}"),
            SpatialError::Budget(m) => write!(f, "budget exhausted: {m}"),
            SpatialError::Io(m) => write!(f, "io error: {m}"),
            SpatialError::StaleCertificate(m) => write!(f, "stale validation certificate: {m}"),
            SpatialError::Backend(m) => write!(f, "backend error: {m}"),
        }
    }
}

impl std::error::Error for SpatialError {}
pub type Result<T> = std::result::Result<T, SpatialError>;
