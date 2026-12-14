# Test G & H — Knowledge Transfer, Adaptation and Hidden Environmental Changes

## 1. Test G — 36 deterministic transfer pairs (6 transformation types × 6 seeds)

Source/target pairs share observation/action schema within each pair so reusing a source program yields schema-valid predictions; semantic changes therefore cause **silent negative transfer** rather than trivial schema errors. Arms:
- **A scratch reference:** target-correct program ceiling (100%) and no-prior abstention (0% coverage).
- **B reuse whole model:** source transition + source reward applied verbatim to target.
- **C reuse individual functions:** source transition + target reward; target transition + source reward.
- **D intentionally invalid prior:** deliberately corrupted/wrong source model applied to target.
- **E validated transfer extension (experimental):** 10 target probes (each action repeated twice then random walk) executed before accepting a transferred model; reject on mismatch.

| Transformation type | Cases | Scratch ceiling | Reuse model acc (zero-shot) | Reuse wrong accepted | Reuse transition only | Reuse reward only | Invalid prior acc | Validation detects invalid reuse | Validation false-accept | Code similarity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| action_rename | 6 | 100.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0.00% | 0.85 |
| parameter_threshold | 6 | 100.00% | 91.08% | 8.92% | 91.08% | 100.00% | 97.00% | 16.67% | 83.33% | 1.00 |
| capacity_effect | 6 | 100.00% | 91.75% | 8.25% | 91.75% | 100.00% | 92.58% | 33.33% | 66.67% | 0.99 |
| dependency_rewire | 6 | 100.00% | 99.67% | 0.33% | 99.67% | 100.00% | 99.67% | 0.00% | 100.00% | 1.00 |
| polarity_semantics | 6 | 100.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0.00% | 0.41 |
| domain_shift | 6 | 100.00% | 86.33% | 13.67% | 86.33% | 100.00% | 89.83% | 100.00% | 0.00% | 1.00 |

Highlights:
- **Silent negative transfer is real**: action-renaming and polarity changes give 0% zero-shot accuracy with 100% accepted wrong predictions; parameter/capacity/domain shifts give 8–14% wrong accepted predictions because most queries do not hit changed boundaries; reward-only reuse is 100% accurate across all types (reward semantics stable in this suite) while transition-only reuse tracks the whole-model errors.
- **Code reuse is mostly copy/edit templates**: similarity ratios 0.4–1.0 (strings differ only in constants/labels); no mechanism-level abstraction or semantic diff.
- **Validation extension is weak without targeted boundary probes**: 10 generic probes detect only 0–100%; false-accept rate 83.3% (parameter threshold), 66.7% (capacity), 100% (dependency rewire — because sequential probes set all dependencies before enabling and mask the dependency difference!). This confirms upstream's lack of validation is dangerous and our extension needs boundary-focused/adaptive distinguishing probes (e.g., probe enable before/after each dependency individually).
- **LLM warm-start transfer (concise local 1.5B subset):**

| Case | Type | Arm | ok | Train exact | Heldout coverage % | Heldout acc % | Calls | Tokens | Sec |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| tr-0-0 | action_rename | scratch | True | False | 100.00 | 30.00 | 2 | 4099 | 28.4 |
| tr-0-0 | action_rename | warm_start | False | None | N/A | N/A | 0 | 0 | 0.0 |
| tr-1-0 | parameter_threshold | scratch | True | True | 100.00 | 100.00 | 2 | 3621 | 27.6 |
| tr-1-0 | parameter_threshold | warm_start | True | True | 100.00 | 100.00 | 4 | 6244 | 45.7 |

LLM warm-start results are limited by the local model and do not demonstrate a reliable mechanism-level transfer; raw generated programs are in `traces/programs/llm_transfer/`.

**Additional confirmed upstream failure (warm-start with strongly invalid prior):** `refine_world_model` on the action-rename target (source program matches none of the target experiences) crashed with `AssertionError: len(crt_experiences) == 0` at `synthesizer.py:250` before making any LLM call (calls=0). `RefineTransitAction.main_call` asserts at least one correct stored experience, so WorldCoder cannot refine from a prior that fits zero new-environment observations; it must re-synthesize from scratch. On the parameter-threshold pair where the prior partly matched, warm-start cost 6,244 tokens / 45.7 s vs scratch 3,621 tokens / 27.6 s (1.72× more tokens) for the same 100% heldout accuracy — no token saving, and duplicated refine calls inflate cost.

## 2. Test H — Hidden environmental changes after learning

Six deterministic hidden-change scenarios (each 6 targeted cases that exercise the changed mechanism + 6 avoiding cases that do not):

| Scenario | Targeted detected | Targeted first-mismatch step | Avoiding detected |
|---|---:|---|---:|
| actuator_polarity | 6/6 (100.00%) | [1, 1, 1, 1, 1, 1] | 0/6 (0.00%) |
| precondition_change | 6/6 (100.00%) | [3, 3, 3, 3, 3, 3] | 0/6 (0.00%) |
| conditional_effect | 6/6 (100.00%) | [2, 2, 2, 2, 2, 2] | 0/6 (0.00%) |
| dependency_change | 6/6 (100.00%) | [2, 2, 2, 2, 2, 2] | 0/6 (0.00%) |
| resource_limit | 6/6 (100.00%) | [4, 4, 4, 4, 4, 4] | 0/6 (0.00%) |
| delayed_consequence | 6/6 (100.00%) | [1, 1, 1, 1, 1, 1] | 0/6 (0.00%) |

- **Detection is 100% only when the changed transition is actually exercised and compared against an observation.** Avoiding policies detect 0/6 in every scenario — hidden mechanism changes are unobservable if no accessible evidence is gathered. This distinguishes **unobservable/unchanged-observation** changes from **accessible-but-uninvestigated** failures; WorldCoder has no proactive search to force the latter.
- Once a mismatch is observed, WorldCoder's `Agent.learn` adds it to `experience_buffer` and `evaluate_and_update` flags inconsistency; native correction then requires an LLM refinement call. No rollback/versioning; no regression suite beyond stored experiences.

### 20-case actuator-polarity reproduction (SafeDecisions failed this 0/20)

| Metric | buffer ≥ minimum (12 preloaded) | buffer < minimum (3, early steps) |
|---|---:|---:|
| Cases | 20 | 20 |
| Detected | 20/20 (100.00%) | 20/20 (100.00%) |
| Detection latency (effective) | 1 transition for all cases | step 20 for all cases (gating) |
| Wrong predictions before detection | 0 (mismatch triggers at first flipped observation) | 19 per case (19000–19 shown in raw) |
| Deterministic re-probe correction | 3 probes → 100% post-correction accuracy | same |

This reproduces the SafeDecisions actuator-polarity failure (SafeDecisions 0/20 because re-scan did not re-probe polarity and execution used stale encoding) and shows **WorldCoder's genuine improvement**: its online prediction/observation consistency check detects the flipped actuator on the first contradictory observation (**20/20**) — provided the changed action is executed and the buffer gating condition is passed. Under the default `minimum_buffer_size=10` and `cur_step` gating, detection can be delayed to step 20 with 19 wrong predictions first. Native recovery still requires LLM refinement; our deterministic 3-probe recalibration (Phase-15 style) restores 100%.

## 3. Verdict

- Transfer observation reduction target 2×: **FAIL/PARTIAL** — valid reward-only reuse is free, but invalid whole-model reuse causes negative transfer; validation probes cost 10 observations and still false-accept many boundary/dependency changes. No genuine mechanism-level transfer demonstrated; code is copied/edited templates.
- Ability to recognize invalid transferred knowledge: **NO in upstream** (only later experience contradiction); our extension detects some types but needs adaptive boundary probes.
- Hidden change detection target 90%: **PARTIAL/PASS conditional on exercising changed mechanism** (100% targeted, 0% unexercised; actuator 20/20 with gating nuance). Proposal: keep contradiction monitoring, add proactive distinguishing probes and version/fingerprint evidence so stale models cannot act silently.
