//! Spatial IR: a versioned, typed mathematical world representation with a
//! lightweight headless execution core, consistency monitoring, mechanism
//! memory, and an agent-facing interface.

pub mod units;
pub mod geom;
pub mod expr;
pub mod model;
pub mod validate;
pub mod integrate;
pub mod relationships;
pub mod consistency;
pub mod memory;
pub mod agent;
pub mod error;
pub mod scene;

pub use error::{SpatialError, Result};
pub use model::*;
pub use integrate::{CoreProgram, SimOptions, SimState, Trajectory, FrameRecord, EventRecord};
pub use validate::{validate_world, require_valid, missing_information, ValidationIssue, Severity};
pub use consistency::{ConsistencyReport, Violation, MonitorConfig, monitor_core_trajectory, check_world_defects, compare_trajectories};
pub use memory::{MemoryStore, PermanentMemory, AdaptiveMemory, WorldStateStore, structural_key};
pub use agent::{AgentEnv, ActionRequest, Observation, StepOutcome, Snapshot, UncertaintyReport, ConstraintReport};
