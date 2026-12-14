# Mechanism selection

## Literature

* Dana Angluin, [Learning regular sets from queries and counterexamples](https://doi.org/10.1016/0890-5401(87)90052-6), Information and Computation 75(2), 1987. A membership answer and an equivalence oracle play different roles. No equivalence oracle exists here.
* Robert Nowak, [Generalized Binary Search](https://nowak.ece.wisc.edu/gbs.pdf). Under equal hypothesis weights, if a query splits N hypotheses into k and N−k, the expected number eliminated is 2k(N−k)/N. Maximize the product divided by cost within the current family. This score has no guarantee when the family omits reality.
* R. A. Howard, [Information Value Theory](https://doi.org/10.1109/TSSC.1966.300074), IEEE TSSC 2(1), 1966. Value depends on the decision and observation cost. We use a split proxy and stop on zero gain inside the family. We do not estimate monetary utility.
* E. Clarke, O. Grumberg, S. Jha, Y. Lu and H. Veith, [Counterexample-Guided Abstraction Refinement](https://doi.org/10.1007/10722167_15), CAV 2000. Separate a counterexample to a model from a violation of a real invariant. The bounded learner eliminates incompatible rules and abstains on family exhaustion. It does not implement a model checker.
* J. Cobleigh, D. Giannakopoulou and C. Păsăreanu, [Learning Assumptions for Compositional Verification](https://ntrs.nasa.gov/citations/20030017771), TACAS 2003. An intermediate guarantee must establish the next assumption. Here the observed revision, scope and success bit determine continuation.
* R. Sutton, [Planning by Incremental Dynamic Programming](https://mlanthology.org/icml/1991/sutton1991icml-planning/), ICML 1991, and Z. Abbas, S. Sokota, E. Talvitie and M. White, [Selective Dyna-Style Planning Under Limited Model Capacity](https://proceedings.mlr.press/v119/abbas20a.html), ICML 2020. Reuse experience while isolating model bias. Synthetic alternatives cannot supply their own reward.
* D. Mayne, J. Rawlings, C. Rao and P. Scokaert, [Constrained model predictive control: Stability and optimality](https://www.sciencedirect.com/science/article/pii/S0005109899002149), Automatica 36(6), 2000. Reconsider the remaining horizon when observations change. No closed-loop stability claim follows for discrete patch menus.

## Reviewed implementations at fixed revisions

* [LearnLib/learnlib at 76e9bdd9d31bd3526f5dd7d18db6d42f21a34f68](https://github.com/LearnLib/learnlib/blob/76e9bdd9d31bd3526f5dd7d18db6d42f21a34f68/algorithms/active/lstar/src/main/java/de/learnlib/algorithm/lstar/AbstractLStar.java) — Incorporate a counterexample and restore table consistency. We use the former and have no equivalence oracle.
* [Z3Prover/z3 at 1dd79b74bb067341230035b6080e727dde24704e](https://github.com/Z3Prover/z3/blob/1dd79b74bb067341230035b6080e727dde24704e/src/smt/smt_context.cpp) — Reset assumption tracking before entering a fresh solver scope. Here a new epoch starts a new session.
* [diffblue/cbmc at b1a6c1778f5173c0531936ad63fdf749706ea026](https://github.com/diffblue/cbmc/blob/b1a6c1778f5173c0531936ad63fdf749706ea026/src/goto-symex/symex_goto.cpp) — Bound-exceeded paths have explicit handling. Here a budget cannot establish a trace.
* [aibasel/downward at 00e36209479b0159b3880ac9d73a19fcd57883e5](https://github.com/aibasel/downward/blob/00e36209479b0159b3880ac9d73a19fcd57883e5/src/search/search_algorithms/eager_search.cc) — Apply a real cost bound and allow reopening when configured. A stopped path is never implicitly complete.
* [Knihalani/nanodisco at 7817e02cbbbafd028502b6894c260973438f739e](https://github.com/Knihalani/nanodisco/blob/7817e02cbbbafd028502b6894c260973438f739e/nanodisco/rule_episodic.py) — Circular memory and iterative soft retrieval suggest bounded storage. Approximate matches are excluded from certification.

## Four choices

1. Preserve scoped empirical observations independently of belief revisions. Test reuse and projection separately.
2. Compose a bounded sequence only through exact observed intermediate states. Compare direct whole-path readback.
3. Split a finite version space per estimated cost and stop at zero discrimination. Measure ranking and stopping separately.
4. Eliminate contradicted candidates and fall back to exact observed answers. Compare disabled updates.

No solver, planner, neural runtime or training library is imported by the engine. No incremental proof is maintained. The small live set is filtered directly. See [ablation results](ABLATION_STUDY.md).
