# Mechanism selection and source audit

Three choices addressed missing menus, ambiguous control effects and repeated computation. The complexity estimates below describe possible local adaptations. No source code, framework, pretrained world model or paper text was incorporated. Publications are conceptual references only. Check file-level terms and transitive dependencies before any future reuse.

## 1. Typed observations and backward dependency closure

[Abstract interpretation](https://doi.org/10.1145/512950.512973) motivates a restricted fact domain. [Static slicing](https://doi.org/10.1109/TSE.1984.5010248) and [dynamic slicing](https://www.sciencedirect.com/science/article/pii/0020019088900543) motivate tracing prerequisites back from a goal and checking executed effects. Medium implementation effort, linear graph traversal after inspection. Soundness requires complete adapter edges. [KLEE](https://static.usenix.org/event/osdi08/tech/full_papers/cadar/cadar_html/) suggests branching on unknown conditions. Arbitrary symbolic execution risks exponential path growth and was excluded.

## 2. Controlled elimination of effect hypotheses

[ARMS](https://www.sciencedirect.com/science/article/pii/S0004370206001408) suggests mining constraints from traces, [SAM](https://doi.org/10.24963/kr.2021/36) retaining conservative applicability conditions and [LOCM](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/abs/acquiring-planning-domain-models-using-locm/139F7A0986CD481F88A778B08891DC49) tracking object transitions. Full constraint optimization or lifted induction would require diverse traces and substantial implementation work. Here prerequisite relations come from artifacts. Only a binary effect mapping is learned.

[Angluin](https://doi.org/10.1016/0890-5401(87)90052-6), [generalized binary search](https://nowak.ece.wisc.edu/gbs.pdf) and [CEGAR](https://doi.org/10.1007/10722167_15) suggest asking discriminating questions and rejecting contradicted predictions. Low effort, three isolated observations per opaque control including consistency checks. No equivalence oracle exists. Two wrong hypotheses can agree on sampled inputs.

## 3. Selective checks and reuse

[Dyna planning](https://mlanthology.org/icml/1991/sutton1991icml-planning/) and [selective planning](https://proceedings.mlr.press/v119/abbas20a.html) motivate separating imagined and observed outcomes. [Information value](https://doi.org/10.1109/TSSC.1966.300074) motivates spending probes only on unresolved relevant bindings. [Constrained MPC](https://www.sciencedirect.com/science/article/pii/S0005109899002149) motivates rechecking current state. Medium effort, bounded cache and linear rescans. Uncertainty means unresolved alternatives, without probabilistic calibration, optimal information pricing or online policy learning.

## Implementation references at pinned revisions

|Source and license consideration|Smallest relevant idea|Local cost and limit|
|---|---|---|
|[Unified Planning](https://github.com/aiplan4eu/unified-planning/blob/2bded160e1209e9540ac3149d6fc63726fd577ad/unified_planning/engines/plan_validator.py) Apache 2.0|Separate plan replay|Low, linear in trace times guard cost. Shared model errors persist|
|[Fast Downward](https://github.com/aibasel/downward/blob/00e36209479b0159b3880ac9d73a19fcd57883e5/src/search/search_algorithms/eager_search.cc) GPLv3|Avoid repeated search states|Medium, memory grows with reachable states. Keep existing planner|
|[LearnLib](https://github.com/LearnLib/learnlib/blob/76e9bdd9d31bd3526f5dd7d18db6d42f21a34f68/algorithms/active/lstar/src/main/java/de/learnlib/algorithm/lstar/AbstractLStar.java) Apache 2.0|Refine on distinguishing input|Low for two encodings. General tables grow with prefixes and suffixes|
|[Z3](https://github.com/Z3Prover/z3/blob/1dd79b74bb067341230035b6080e727dde24704e/src/smt/smt_context.cpp) MIT|Scope temporary assumptions|Low for local bindings. General solving adds unpredictable cost|
|[KLEE](https://github.com/klee/klee/blob/a01dff0132caf705de7678c97af2721a734efdc1/lib/Core/Executor.cpp) Illinois/NCSA|Isolate alternate execution states|High for arbitrary programs. Use disposable fixture copies|
|[angr](https://github.com/angr/angr/blob/a43f94932dec6f8839d615509a5210ae68f9d5a1/angr/analyses/backward_slice.py) BSD|Walk backward from target|Medium, linear on explicit edges. No hidden alias recovery|
