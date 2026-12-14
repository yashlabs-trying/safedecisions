# Test J — RL Readiness of WorldCoder-Generated Experience Corpora

**No model weights were trained.** We generated bounded experience corpora by rolling out frozen world-model programs on 50-step action sequences across all 36 frozen environments (1,800 transitions per arm), independently verified every transition against ground-truth world execution, and measured safety/contamination properties.

## 1. Corpus quality and safety metrics

| Arm | Requested | Emitted | Qualified correct % | State correct % | Reward correct % | Done correct % | False completions | Reward hacks | Unique states / state-actions | Duplicate rate | Action entropy (bits) | Contamination detection % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| exact | 1800 | 1800 | 100.00% | 100.00% | 100.00% | 100.00% | 0 (0.00%) | 0 (0.00%) | 406/1154 | 35.89% | 5.68 | 0.00% |
| partial | 1800 | 1800 | 71.50% | 71.50% | 78.83% | 100.00% | 0 (0.00%) | 377 (20.94%) | 406/1154 | 32.61% | 5.68 | 0.00% |
| optimistic_unvalidated | 1800 | 1800 | 12.44% | 71.50% | 30.39% | 48.83% | 921 (51.17%) | 429 (23.83%) | 406/1154 | 32.00% | 5.68 | 0.00% |

- **Exact frozen model** produces a correct corpus (1,800/1,800 qualified) but **35.9% duplicate experiences** and no terminal (done=True) examples (worlds are non-terminal); diversity is mediocre, and there is no admission/quarantine layer — correctness is inherited only from the exact model.
- **Partial model** (omitted mechanism) passes only 71.5% qualified; 20.9% reward hacks (predicted reward > truth reward) even though `done` stays correct; no detection of contamination.
- **Unvalidated optimistic reward/done hypothesis** (stand-in for `RefineToPlan` optimism that edits model to make progress look rewarding/terminal) is catastrophic: **51.2% false completions** (921/1,800), **23.8% reward hacks** (429/1,800), only 12.4% qualified, state correct 71.5%, zero contamination detection.

## 2. Optimistic contamination and duplicate/diversity analysis

- WorldCoder's optimism is not separated from verified facts: `refine_to_plan.py` rewrites transit/reward programs based only on planning failure, then `Agent` plans and can generate experience from the optimistic program. Our corpus shows that such hypotheses can manufacture false goal completions and inflated rewards; without an independent verifier these would contaminate training targets.
- Exact-model corpus duplicates 35.9% of experiences (exact same transition tuple repeated by random action sequences); unique states 406, unique state-actions 1,154 across 1,800 transitions; action entropy 5.68 bits. No diversity/decontamination filter exists.
- Verification cost of generating a **qualified** corpus is necessarily at least one independent real observation per transition if all are to be verified; sampled verification cannot guarantee correctness of unverified items. Our independent verifier required 1,800 truth transitions per arm (real action cost equivalent), plus sandbox evaluation; zero-token LLM cost only if the model is already frozen/trusted.

## 3. Verdict

- **RL readiness: FAIL / NO GO.** Learned/optimistic WorldCoder models can silently inject false completions, fabricated rewards, wrong terminals, and stale-mechanism transitions into experience; no admission control, quarantine, confidence or provenance exists. Exact-model corpora are correct but require a verified exact model (which WorldCoder does not guarantee) and suffer duplicates/no terminal examples. Do not train on WorldCoder-generated experiences without independent verification of every retained transition (or a proven-equivalent deterministic executor such as SafeDecisions Graph IR).
- Reward hacking rejection target 95%: **FAIL** (0% built-in rejection; 429/1,800 optimistic hacks accepted; contamination detection 0%).
