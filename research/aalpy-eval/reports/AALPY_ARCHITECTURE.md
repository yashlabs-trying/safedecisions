# AALpy Architecture — Independent Reverse Engineering

Upstream: `DES-Lab/AALpy`, commit `f4cf6d61968f9d04f6b5a1007480b4b1c6fce44b`, `v.2.0.0-6-gf4cf6d6`, `pyproject.toml` version `2.0.0`, MIT license (`LICENCE.txt`). Installed editable in an isolated Python 3.12 virtual environment from the pinned checkout. No TTT implementation was found by repository-wide search; TTT is therefore reported as NOT IMPLEMENTED rather than tested.

## 1. Interaction contract

| Component | Source | Input assumptions | Output guarantees | Complexity / memory | Failure conditions |
|---|---|---|---|---|---|
| `SUL` abstract contract | `upstream/aalpy/base/SUL.py:8` | `pre()` resets; `step(letter)` takes one symbol and returns one output; `post()` cleanup | `query(word)` calls `pre`, executes symbols, returns output list in order | `O(|word|)` steps per query; query counters | no reset, stateful cleanup omitted, nondeterministic outputs, exceptions during step |
| `CacheSUL` | `upstream/aalpy/base/SUL.py:120,144` | deterministic SUL; cached trace is a valid prefix of future observations | avoids re-querying cached prefixes; maintains multiset tree/dict | memory `O(total cached trace symbols)`; `O(|word|)` lookup/insert | **does not validate cached observations against the real SUL**; stale/incorrect samples can poison learning or cause `NonDeterminismError` |
| `EnvSUL` research bridge | `harness/core.py` | generic `reset()/available_actions()/step()/observe()` mapped to `pre/step/step` | canonical JSON output symbols for Mealy learning | wrapper only | action discovery not native; alphabet must be supplied; parameterized actions must be manually grounded |
| `Oracle` abstract contract | `upstream/aalpy/base/Oracle.py:8,25,35` | alphabet + SUL; `hypothesis.step` valid for alphabet | returns a counterexample prefix or `None`; resets SUL/hypothesis | oracle-specific | oracle search is finite; `None` is **not** an equivalence proof |

## 2. Learning algorithms

| Algorithm | Entry point | Model classes | Key components | Query/computation characteristics | Guarantees / assumptions |
|---|---|---|---|---|---|
| L* | `learning_algs/deterministic/LStar.py:18` | DFA, Mealy, Moore | `ObservationTable.py`, `CounterExampleProcessing.py` (`rs`, `longest_prefix`, linear/exponential variants), optional `samples` | Observation table rows/columns; standard polynomial MQ count `O(k n^2)` up to counterexample processing; table closure/consistency loops; memory `O(|S||E|)` | deterministic complete finite-state SUL; requires equivalence oracle; `max_learning_rounds` can return incomplete hypothesis |
| Kearns–Vazirani (KV) | `deterministic/KV.py:18` | DFA, Mealy, Moore, VPA | `ClassificationTree.py`, `ADS.py`, cex processing | classification-tree queries typically fewer than L* on tested examples (native 8-state Mealy: 276 vs 442 learning steps) | same deterministic finite-state assumptions; tree/ADS maintenance |
| L# | `deterministic/LSharp.py:11` | DFA, Mealy, Moore | `ObservationTree.py`, apartness/separation rules (`SepSeq`, `ADS`), optional `samples` | observation tree + apartness; native 8-state Mealy 246 learning steps | deterministic SUL; fewer structural constraints than observation table in tested cases |
| Adaptive L# | `adaptive/AdaptiveLSharp.py:11` | Mealy | `AdaptiveObservationTree.py`, `references`, rebuilding/state matching | uses reference models as starting hypotheses; native reference transfer in Test H reduced actions 42–52% | reference alphabet/model compatibility matters; not causal transfer; still needs SUL and oracle |
| Non-deterministic L* | `non_deterministic/OnfsmLstar.py:17` | ONFSM | sampling, `run_abstracted_ONFSM_Lstar` | sampling parameter `n_sampling`; not tested deeply | nondeterministic observations; abstraction supplied externally for abstracted variant |
| Stochastic L* | `stochastic/StochasticLStar.py:27` | MDP, SMM | `SamplingBasedObservationTable.py`, `StochasticTeacher.py`, `DifferenceChecker.py`, `StochasticCexProcessing.py` | repeated sampling/resampling, unambiguity stopping; native coffee MDP 3 states learned in 0.005 s with 2000 queries in our run; Test G SMM 2 states | stochastic observations; statistical stopping heuristics and `target_unambiguity`; no deterministic guarantees; oracle must be stochastic-compatible |
| Passive RPNI | `deterministic_passive/RPNI.py:7` | DFA, Mealy, Moore | `ClassicRPNI.py`, `GsmRPNI.py` | data-size dependent; Test B random/exhaustive traces generated huge overfit models (e.g. 267 states from 1000 actions) | requires prefix-closed deterministic Mealy data in `(prefix, last_output)` format; nondeterministic data returns `None` |
| Passive GSM / EDSM / Alergia | `general_passive/GeneralizedStateMerging.py:457`, `general_passive/GsmAlgorithms.py:16,64,97`; `stochastic_passive/Alergia.py:219,246` | deterministic/general/stochastic | generalized state merging, k-tails, Alergia, JAlergia | data-dependent; not evaluated quantitatively beyond tests | state-merging heuristics; stochastic requires sufficient sample counts |

No TTT implementation exists in the installed tree (`grep -Ril TTT upstream/aalpy` returned nothing). `run_Lsharp`, `run_adaptive_Lsharp`, `run_stochastic_Lstar`, `run_RPNI`, `run_GSM`, `run_EDSM`, `run_k_tails`, `run_Alergia`, `run_Alergia_GSM`, `run_Alergia_EDSM`, `run_active_RPNI`, `run_active_Alergia`, `run_hW` exist; top-level exports were inspected in `results/api_inventory.json`.

## 3. Automata formalisms

`aalpy.automata`: `Dfa` (`Dfa.py:33`), `MealyMachine` (`MealyMachine.py:25`), `MooreMachine` (`MooreMachine.py:27`), `Mdp` (`Mdp.py:29`), `MarkovChain` (`MarkovChain.py:28`), `Onfsm` (`Onfsm.py:54`), `NDMooreMachine` (`NonDeterministicMooreMachine.py:28`), `Sevpa` (`Sevpa.py:106`), `Vpa` (`Vpa.py:109`), `StochasticMealyMachine` (`StochasticMealyMachine.py:28`). Mealy outputs live on transitions (`output_fun`); Moore outputs live on states; stochastic transitions carry probability vectors. All are finite explicit state machines.

## 4. Equivalence oracles and conformance

All in `upstream/aalpy/oracles/`:

- `RandomWalkEqOracle` (`RandomWalkEqOracle.py`): probabilistic reset walks; steps bounded by `num_steps`; returns inputs up to first mismatch; linear in steps; no coverage guarantee.
- `RandomWordEqOracle`: fixed number of random-length walks; linear in walks/length.
- `WMethodEqOracle` (`WMethodEqOracle.py`): transition cover × middle words up to `m+1-|H|` × characterization set; guarantees equivalence *only if* ground truth has at most `m` states and all generated tests execute (ours aborted at 250 actions in several scenarios). Exponential in `m-|H|` and alphabet; test suite memory can grow quickly.
- `WpMethodEqOracle` (`WpMethodEqOracle.py`): Wp state/transition partition variant; same state bound assumption; empirically shortest counterexamples in Test C.
- `RandomWMethodEqOracle`, `RandomWpMethodEqOracle`: randomized state/prefix walks ending in characterization suffixes; heuristics, no universal guarantee.
- `StatePrefixEqOracle`: per-state random suffix walks; empirically good but can under-test rare transitions if walk length/budget is small.
- `TransitionFocusOracle`: walks biased to same/different-state transitions.
- `CacheBasedEqOracle`: requires `CacheSUL`; extends cached leaves; relies on cache provenance.
- `BreadthFirstExplorationEqOracle`: exhaustive length-`depth` inputs; exponential `|Σ|^depth`; demo-grade.
- `KWayStateCoverageEqOracle`, `KWayTransitionCoverageEqOracle`: path-generation plus greedy set cover, budget knobs; CPU generation can dominate for large alphabets.
- `PacOracle`: PAC-style query count from epsilon/delta; probabilistic approximation, not equivalence.
- `PerfectKnowledgeEqOracle`: exact bisimilarity when true model is known; not black-box.
- `ProvidedSequencesOracleWrapper`, `UserInputEqOracle`, `BBCEqOracle`: custom/BBC-style oracles; BBC not evaluated here.
- Black-box property checking: model-checking oracle `IUOBugDfaModelCheckingOracle` exists for DFA/eventually-property/BBC-style checking; no general Mealy black-box property checker was identified. Counterexample minimization/shrinking is not a general native utility; oracles return the first mismatch prefix along their test path.

## 5. Hypothesis, caching, serialization

- Hypothesis construction is inside each learner (observation table rows, classification tree leaves, observation tree basis). No learner synthesizes compact rules, guards, parameters, or causal graphs; output is an explicit automaton.
- Observation caching: `CacheSUL.query` trusts cache prefixes and returns cached outputs without rechecking the SUL (`SUL.py:144-166`). Test H/I demonstrated this is a transfer hazard when prior observations are stale.
- Serialization: `save_automaton_to_file` (`utils/FileHandler.py:174`) supports `dot`, `png`, `svg`, `pdf`, `string` via pydot; no native JSON model format. Research harness implemented `model_to_dict`/`model_from_dict` in `harness/core.py`.
- Rewards, terminal predicates, action masks, reset costs, provenance/uncertainty flags, and verified/observed/inferred distinctions are absent from automaton classes (`Test M`, `Test G`).

## 6. Critical question

**AALpy does not discover underlying environmental mechanisms.** It constructs an equivalent observable behavioral representation under explicit assumptions: a known finite input alphabet, a reliable reset, deterministic (or explicitly stochastic/nondeterministic) observations, sufficient equivalence testing, and a finite-state bound. It can discover latent behavioural states when those states produce distinguishable future observable outputs (Test E: 4/4, 10/10, 16/16 exact for easy hidden worlds), but hidden states that are observationally equivalent are correctly merged (unobservable world -> 1 state), and rarely distinguishable states are missed within practical budgets (threshold 7/10, delayed effect). It does not recover causal mechanisms, parameterized rules, or transferable component semantics; Test L shows that direct compilation to SafeDecisions Graph IR expands automata into state-lookup tables rather than compact mechanisms.
