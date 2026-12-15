# Next Research Roadmap

1. **Entity/parameter lifting and decomposition** — lift grounded rules into
   entity-indexed Graph IR templates; measure rule-size and observation reduction on
   successful and negative transfer.
2. **Scalable synthesis architecture** — feature selection / local dependency
   discovery, incremental per-rule synthesis, candidate caching, bounded symbolic search
   in Rust; target ≥16 independent variables and 100-deep dependency chains.
3. **Hidden-state and delayed-mechanism discovery** — bounded local state-machine
   induction with observability tests; distinguish unobservable aliasing from missing
   state; quantify rare-delay detection bounds.
4. **Hypothesis library beyond fixed templates** — automatic candidate proposal from
   observations (possibly optional local LLM with restricted AST parsing and
   independent validation); measure false-agreement risk and require model-class
   uncertainty.
5. **Validation coverage algebra** — explicit per-rule state-condition coverage sets
   and refusal boundaries; calibrated coverage/accuracy curves; reduce low-budget
   “validated yet wrong” cases.
6. **RL reward semantics** — independent reward/terminal verification synthesis for
   restricted environments, adversarial reward-hacking fuzzing, experience lineage and
   durable invalidation store.
7. **Economic amortization** — persisted reusable rule libraries across versions/deploys,
   incremental construction, measure break-even on realistic repeated decision workloads.
8. **Hardening** — production resource guards (time/CPU/memory), pinned driver path,
   bounded evidence retention, security review of any optional LLM/proposal channel.
