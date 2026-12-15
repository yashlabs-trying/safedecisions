# Original Research Roadmap

1. **Latent-state bridge/abstraction research:** generic observation-to-data abstraction; finite-register plus arithmetic-counter theory; hidden-mode/counter inference; verify on V2 hidden 20 then fresh V3. Smallest experiment: implement a Java/Python SUL bridge for hidden_mode/hidden_gate with finite abstraction and Graph IR translation; measure 80-step.
2. **Scalable compositional synthesis:** extend our AST/SyGuS with entity indexing/arrays, relational constraints, modulo/polynomial/conditional templates, and counterexample-guided grammar refinement; target mod/coupled/SQLite/permissions. Compare against cvc5 offline; avoid benchmark-specific grammars.
3. **Verification/fidelity separation:** mandatory independent verifier, assumption/provenance checks, bounded/inductive model verification and reality counterexample probing; no model proof credited as fidelity.
4. **Two-memory production layer:** safe serializer/parser, schema/parameterized retrieval, adversarial promotion, versioned invalidation, drift integration; measure cold/warm across genuinely new families, not repeated identical tasks.
5. **Combined research:** only after 1–4, test RALib-inspired hidden registers + cvc5 synthesis + memory on fresh V3; require independent no-leakage evaluation and ablations.
6. **Economics/lifecycle:** full cold/warm cost, break-even, memory/CPU budgets; eliminate dependencies that do not produce measurable API gains.

Do not add another repository until these targeted mechanisms are integrated and qualified against fresh sequential curricula.
