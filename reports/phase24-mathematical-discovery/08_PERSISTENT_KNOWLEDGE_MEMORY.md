# Persistent Knowledge Memory (Functional Implementation)
## Implemented and independently exercised
`phase24/memory.py` implements a JSON-persisted store separate from runtime state:
- **MEMORY A**: established reusable mechanisms (promoted after ≥2 independent environment acceptances);
- **MEMORY B**: experimental/uncertain mechanisms; revoked patterns are excluded from retrieval.
Each record stores family, numeric parameter schema/values, schema key (observed count/types/actions), assumptions/preconditions, counterexamples, environments/applications, challenges, accept/reject counts, adaptations, created run and verification status. `SimpleParameterCache` is a simpler exact-parameter cache baseline. Engine integration logs write, retrieve, challenge, accept, reject, revoke, promotion and (via lifecycle test) adaptation. Persistence is JSON with atomic replace; both curriculum and functional tests reload memory from disk for each environment.

## Proof from instrumentation (`raw/memory_functional_test.json`)
- **Cross-process persistence:** writer subprocess wrote a pattern, retrieved/challenged/accepted it; a separate reader subprocess loaded the file, retrieved the writer's pattern and saw prior stats (`persistence_proven=true`, `reader_retrieved_writer_pattern=true`).
- **Engine integration on black-box environments:** observed event names include `write`, `write_existing_pattern`, `retrieve`, `challenge`, `accept`, `promote`, `reject`, `revoke` (8 event types). Raw events show writes/retrievals/challenges, promotions to Memory A, rejects and revocations.
- **Controlled lifecycle exercise:** a good pattern accepted in two independent environments was promoted to Memory A and adapted `cap 2→3` (`adaptations_recorded=1`); an injected deliberately wrong pattern was rejected twice, revoked, and **not returned by subsequent retrieval** (`revoked_pattern_retrieved_again=false`). The adaptation event was exercised by this controlled lifecycle test, not naturally triggered during curriculum training (adaptations=0 there).
- **Curriculum final snapshots:** `raw/curriculum_memory/` preserves B_cache, C_memory and D_memory_adversarial stores (final snapshots ~35–126 KB); event histories and stats are in `raw/curriculum_results.json`. Memory consumption remained tiny; no memory limit issue.

## Honest limits
The store transfers family priors, numeric parameter ranges/values and schema matching, not full action-role mappings across randomly named actions; it has no structured dependency graph, cross-mechanism partial reuse or causal representation matching yet. Curriculum evidence shows growth/write/challenge/revocation but no sustained performance benefit; retrieval can prime wrong families and validation failures trigger revocation. Functional implementation is proven; beneficial knowledge accumulation is not.
