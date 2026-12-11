# Verification Receipts

## Format (compact, versioned)

```json
{
  "receipt_version": 1,
  "engine_version": "safedecisions-phase2-1",
  "engine_digest": "sha256(binary)",
  "model_digest": "sha256(spec bytes)",
  "state_digest": "sha256(canonical state map)",
  "state_fp_digest": "sha256(relevant fingerprint)",
  "action_digest": "sha256(plan/action labels)",
  "policy_digest": "...",
  "scope": "action | plan | reachability | lookahead",
  "horizon": 1,
  "verdict": "SAFE | UNSAFE | UNKNOWN",
  "verification_complete": true,
  "assumptions": {"fk_required": true, "triggers_digest": "..."},
  "predicted_digest": "sha256(predicted projection)",
  "evidence_digest": "...",
  "receipt_digest": "sha256(all other fields)"
}
```

`receipt_digest` detects accidental or tampered field edits. It is **not** a signature
and provides no authentication; the trust boundary is the local user/process. No
cryptographic infrastructure was added because there is no cross-trust-boundary use.

A receipt records evidence; it is **not** an authorization token. The execution policy
decides whether a valid SAFE receipt may execute.

## What is bound

* Engine binary digest (rebuild invalidates).
* Model spec bytes (any model change invalidates).
* Canonical state map and the decision-relevant state fingerprint.
* Exact action/plan labels.
* Policy/assumptions (FK enabled, trigger digest, protected paths).
* Scope, horizon, verdict, completeness.
* Predicted final projection digest (checked after execution).

## Qualification (`drift_receipts.json`)

| Test | Result |
|---|---|
| Fresh receipt revalidates | VALID |
| Unsupported receipt version | UNKNOWN |
| Incomplete verification | UNKNOWN |
| Model digest changed | INVALID |
| Cross-state reuse | INVALID |
| Stale fingerprint (row/worktree/ref/index) | INVALID |
| Policy/assumption change | INVALID |
| Tampered verdict | INVALID |
| Wrong action | INVALID |
| Wrong state | INVALID |

All 5 stale/tampered/wrong-action/wrong-state guarded executions were refused; both
valid ones executed and matched the predicted projection.

## Limitations

* No signature/authentication; local integrity only.
* No expiry timestamp; freshness is fingerprint-based, not time-based.
* A receipt says nothing about unmodeled state or concurrent changes except through the
  fingerprint scope.
* Git execution remains non-atomic (see `EXECUTION_GUARD.md`).
