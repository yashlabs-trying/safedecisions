# Findings and limits

* The frozen cyclic dependency cases 4 and 46, unpublished-schema case 20 and
  insufficient-capacity case 50 exhausted their modeled frontiers. No execution
  followed. These are bounded outcomes.
* File case 39 was declined for a symbolic link. Arbitrary paths and hostile
  repositories are outside this local test harness.
* A development HTTP fault reset changed observed health before the old model
  predicted it. Stopping the affected process before reset removed the mismatch
  before the freeze. Forced unsafe Git probes changed rejection state. See
  REAL_TRANSITION_FIDELITY.md.
* The old assignment shortcut matched names without enforcing full semantics.
  The parser overflowed the debug test stack. Both changes have regression tests.
* The fixed manifest is not a statistically independent sample of engineering
  projects. Some tasks are reduced variants. See CROSS_SYSTEM_RESULTS.md.
* Changing input size, machine load and process boundaries affect latency. No
  measurements establish a universal breaking point or production SLA.
* The configured environment did not expose DEEPSEEK_API_KEY. No paid endpoint or
  alternative model was used. Mini-SWE and semantic translation remain untested.
* The generic plan verifier can stop at termination without rejecting trailing
  actions. This requires a separate regression and hardening before any pilot.
  The qualification domains have no early termination predicates.
