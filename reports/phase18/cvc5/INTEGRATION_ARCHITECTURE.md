# cvc5 Experimental Integration Architecture

Experimental pipeline (`research/cvc5/experiments/sygus_pipeline.py`):

```
observed transitions from authorized V2 interaction
 -> per-action/per-state-variable examples
 -> bounded generic integer/boolean grammar (depth-bounded E0/E1/E2/B0/B1)
 -> cvc5 SyGuS synthesis under equality constraints for train examples
 -> evaluate synthesized lambda on independent examples
 -> fresh real-environment probes; add mismatches (CEGIS) and re-synthesize
 -> independent held-out 80-step state+acceptance accuracy
```

Grammar primitives (generic, not benchmark-specific): constants observed from state/target plus range boundaries, state variables, int +,-,*, modulo/division (expanded variant only), if-then-else, comparisons/equality/distinct, Boolean and/or/not. Action labels are grounded; each label gets own pre/effect functions. No exact hidden solution is inserted; `mod` is a general arithmetic operator and expanded grammar is clearly reported.

Limits: functions are per grounded action; no entity/parameter lifting; no Graph IR renderer for cvc5 lambda terms (results measured in Python/cvc5 evaluator only); no reward/termination/invariant synthesis; no hidden/partial observation; no actual SafeDecisions runtime integration. cvc5 would remain an offline optional dependency.
