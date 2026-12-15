# Remaining Weaknesses

## Scientific

1. **Scalability of compact deterministic synthesis:** terminates around 8 independent
   variables at 15s; 4 variables only fully in scope. Explicit-state learning fails even
   earlier. No general decomposition/parameter lifting yet.
2. **Evidence-dependent discovery:** rare delayed mechanisms, hidden state and
   unexercised defects can escape within bounded budgets; absence of counterexample is
   not equivalence.
3. **Unsupported mechanism families return UNKNOWN:** string/non-typed observations,
   hidden parity state and complex software are not modeled; this is honest but limits
   coverage.
4. **Competing hypothesis model incompleteness:** when the true mechanism is outside the
   candidate library, wrong survivors can briefly agree (4 wrong agreements in outside-
   grammar tests) before elimination; agreement is not proof.
5. **Transfer scope:** positive/negative transfer validated only on synthetic activation
   mechanisms; no qualified cross-family or structural-remapping transfer.
6. **Low-budget construction hallucination:** validated/short-validation low-budget
   models still can be wrong; policy relies on refusal/validation scope.

## Engineering

1. **Synthesis cost:** Python synthesis ~19s for SQLite model; no synthesis cache across
   structurally identical environments; no parallelism.
2. **Process-wrapper overhead and environment limits:** simulation via JSON driver is
   ~1M transitions/s, not peak core throughput; no production timeout/CPU/memory limit
   in `discover_environment` (evaluation applies signal timeout only for scalability).
3. **Persistence:** evidence and rule versions are JSON/in-memory, not a durable
   database; retention caps and lineage queries are minimal.
4. **RL verifier contract:** reward/terminal verification is caller-supplied; no general
   independent reward semantics synthesizer.
5. **Deterministic grammar bindings:** grounded actions compiled per label; not fully
   parameterized entity templates, increasing rule count for large alphabets.
6. **Duplicate-heavy corpus:** generated candidate experiences have high duplicate rate
   (e.g., Test I 392 duplicate rejections out of candidates); diversity engineering is
   limited.
