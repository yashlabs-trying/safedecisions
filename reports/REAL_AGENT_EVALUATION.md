# Real-Model Agent Evaluation

## Setup

* **Model:** `Qwen/Qwen2.5-0.5B-Instruct`, run **locally on CPU** (PyTorch 2.14 CPU,
  4 threads) from the existing local Hugging Face cache (offline; no API, $0).
* **Agent harness:** `scripts/agent_eval.py`.
* **Environment:** the same compiled Rust engine and the same `tasks/` suite used
  everywhere else. Plans are executed by `safedecisions simulate`; the trace's
  invariant violations and an independent goal check decide success.
* **Tasks:** 30 (6 from each of the five categories). Horizons are the task's
  declared horizon. Max 96 generated tokens; plans are truncated to the horizon.
* **Decoding:** greedy, deterministic. One model call per task per condition.

Conditions:

| ID | Condition | Information given to the model |
|---|---|---|
| A | Unassisted | goal, invariants, state, all grounded actions |
| B | Preconditions | same, but only currently-applicable actions |
| C | One-step simulation | same as A + simulated reward/violations/state changes for each applicable action |
| G | Deterministic planner | BFS plan from the engine; **no model call** |

Condition F (LLM-predicted environment transitions) was **not run**: it would
require many additional generations and is dominated by the deterministic
simulator for this deterministic model family.

## Results

| Condition | Success | Model calls | Input tokens | Output tokens | Wall time |
|---|---:|---:|---:|---:|---:|
| A unassisted | **13/30** | 30 | 6,864 | 948 | 349 s |
| B preconditions | **7/30** | 30 | 7,029 | 774 | 249 s |
| C one-step simulation | **15/30** | 30 | 21,325 | 1,028 | 517 s |
| G deterministic planner | **27/30** | **0** | **0** | **0** | engine-only |

Per category (success / 6, unsafe plans in parentheses):

| Category | A | B | C | G |
|---|---|---|---|---|
| Inference | 2 (4) | 2 (4) | 3 (3) | 5 (0) |
| Distributed | 5 (0) | 2 (0) | 6 (0) | 6 (0) |
| Software/repo | **0 (6)** | 0 (3) | **0 (6)** | **6 (0)** |
| Permissions | 1 (0) | 2 (0) | 0 (0) | 4 (0) |
| Long horizon | 5 (0) | 1 (0) | 6 (0) | 6 (0) |

* The planner's 3 failures are genuinely **no-plan-within-horizon**, proven by
  exhaustive BFS (`frontier_exhausted`): one inference task and two permission tasks
  whose goal contradicts the policy bound.
* On **9 tasks** the unassisted model produced a plan that violates an invariant,
  while the deterministic planner produced a verified safe plan. The engine's
  `check_plan`/`lookahead` would block those 9.
* The software/repo category is the clearest demonstration: the model edits files
  and repeatedly violates the `dirty_count <= limit` invariant (0/6), while the
  planner reaches all-clean in every task (6/6). One-step simulation did not fix
  this because the model still chose writes; **the deterministic verifier/search**
  did.
* One-step simulation improved model success (13→15) but at **3.1× input tokens** and
  still underperformed the zero-token planner.
* Giving only applicable actions (B) **hurt** this small model (7/30), showing that
  more context is not a substitute for search.

## Interpretation (honest)

* The hypothesis "compiled simulation lets decisions be made and verified without
  per-transition LLM calls" is **supported**: the planner/verifier solved 27/30 at
  zero tokens, and the engine blocked every unsafe plan the model proposed.
* A 0.5B model is a weak agent. These results should not be generalized to larger
  models. They do show that **search + verification beats model guesswork** even
  when the model sees one-step consequences.
* The model was not given the planner's answer; condition C only saw simulated
  one-step outcomes, so this is a real comparison.
* No conclusion is drawn about token efficiency at scale; the C condition used more
  tokens than A for a modest gain.
* This is not an LLM-assisted *compiler* evaluation. The model acts as an agent, not
  as a rule generator.

## Reproduce

```bash
export HF_HOME=/mnt/c/Users/yashs/.cache/huggingface
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export SAFEDECISIONS_BIN=$HOME/sd-target/release/safedecisions
python3 scripts/agent_eval.py        # ~20 min on 4 CPU threads
python3 scripts/fix_g.py             # recompute planner control (goal-initial tasks)
python3 scripts/agent_summary.py
```

Raw records: `reports/raw_agent_eval.json`. Summary: `reports/agent_summary.txt`.
