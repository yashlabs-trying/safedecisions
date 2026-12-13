//! SafeDecisions: a compile-once, simulate-repeatedly, verify-before-acting
//! graph simulation and decision engine.

pub mod value;
pub mod ir;
pub mod expr;
pub mod compile;
pub mod state;
pub mod exec;
pub mod search;
pub mod assign;
pub mod verify;
pub mod bench;
pub mod taskgen;

pub use value::Value;
pub use compile::{Program, Action, VarInfo, VarKind};
pub use state::State;
pub use exec::{ReferenceExecutor, IncrementalExecutor, StepOutcome};
pub use verify::Verdict;
pub use search::{SearchConfig, SearchAlgorithm, PlanResult};

/// Engine-wide error type. Every failure is explicit; nothing is silently
/// coerced into a safe/zero value.
#[derive(Debug, Clone)]
pub enum EngineError {
    Parse(String),
    Type(String),
    Unsupported(String),
    Eval(String),
    Overflow(String),
    DivisionByZero(String),
    ActionRejected { which: String, reason: String },
    InvariantViolation { name: String },
    Cycle(String),
    Budget(String),
    Io(String),
    Internal(String),
}

impl std::fmt::Display for EngineError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            EngineError::Parse(m) => write!(f, "parse error: {m}"),
            EngineError::Type(m) => write!(f, "type error: {m}"),
            EngineError::Unsupported(m) => write!(f, "unsupported: {m}"),
            EngineError::Eval(m) => write!(f, "evaluation error: {m}"),
            EngineError::Overflow(m) => write!(f, "arithmetic overflow: {m}"),
            EngineError::DivisionByZero(m) => write!(f, "division by zero: {m}"),
            EngineError::ActionRejected { which, reason } => {
                write!(f, "action rejected ({which}): {reason}")
            }
            EngineError::InvariantViolation { name } => {
                write!(f, "invariant violated: {name}")
            }
            EngineError::Cycle(m) => write!(f, "dependency cycle: {m}"),
            EngineError::Budget(m) => write!(f, "budget exhausted: {m}"),
            EngineError::Io(m) => write!(f, "io error: {m}"),
            EngineError::Internal(m) => write!(f, "internal error: {m}"),
        }
    }
}

impl std::error::Error for EngineError {}

pub type Result<T> = std::result::Result<T, EngineError>;

pub mod compact;
pub mod session;
