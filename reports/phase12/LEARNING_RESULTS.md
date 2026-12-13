# Blind evaluation and correction

## Frozen protocol

The benchmark definitions and holdout split were committed at 1e930e7, before running discovery. Each of six groups has one development and three evaluation environments. Two evaluation environments have stochastic behavior. The 16 deterministic evaluation cases contributed 350 disjoint state/action pairs and 106 two-step paths with both steps drawn from that partition. A trajectory counts as correct only if the first prediction reaches the true intermediate state and the second matches. Paths can share transitions and should not be treated as independent trials.

The first trial used the promotion rule documented in the original experiment at 8bce713. Its errors are retained. The later fix is described separately below. All confidence intervals here are descriptive two-sided 95% Wilson intervals. Transitions within each environment share rules, so generalization to new environments is much less certain than the pair counts imply.

| Method | Correct / attempted | Coverage | Exact paths / 106 | Acquisition probes |
|---|---:|---:|---:|---:|
| A privileged manual |350/350|100%|106|0|
| B local model only |228/350|100%|43|0|
| C random exact lookup |0/0|0%|0|1054|
| D active exact lookup |0/0|0%|0|313|
| E random plus symbolic refinement |337/337|96.3%|95|1054|
| F targeted hybrid |347/350|100%|102|313|
| G restore F |347/350|100%|102|0 additional|

The manual ceiling knows the operational rules. Its selected transitions were also checked with the native bridge. Lookup-only C and D have no generalization mechanism and cannot cover disjoint queries. They should not be used to claim a win for active learning. E and the matched symbolic-only active control are the useful comparisons. Reuse preserved every F mistake.

## Probe curve

Number correct out of 350, including abstentions in the denominator. Probe ceilings apply per environment. Early stops are carried forward.

| Budget | A | B | C | D | E | F | G | Active without LLM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 |350|228|0|0|267|228|347|267|
| 10 |350|228|0|0|298|286|347|286|
| 25 |350|228|0|0|340|347|347|347|
| 50 |350|228|0|0|347|347|347|347|
| 100 |350|228|0|0|337|347|347|347|
| 250 |350|228|0|0|337|347|347|347|

At ten probes F answered 337 of 350. It reached its final result with 14–25 probes per environment, averaging 19.56. E reached 347 correct with 746 probes and subsequently discovered a contradiction and abstained on 13 cases. F needed 313 probes for 347 correct, a 2.38× reduction at that checkpoint. The 5× target was missed. The symbolic active control had the same post-probe counts as F and better initial forecasts. There is no measured justification to run the LLM by default.

## Accuracy and evidence failure

F's conditional and unconditional accuracy was 99.14% (95% interval 97.51–99.71%). Coverage was 100% (98.91–100%). It matched every held-out query for 42 of 43 action families. This measures behavioral agreement on sampled cases, not recovery of the true source code. B reached 65.14% (60.01–69.95%). E reached 100% conditional precision (98.87–100%) at 96.29% coverage (93.75–97.82%).

Among 162 actual rejections, F incorrectly predicted one acceptance. It also predicted two rejections for valid operations. The three errors all arose on warehouse purchase. The first grammar lacked a disjunction. A spurious stock threshold explained all acquired evidence. Two extra challenge observations happened to agree. Those observations did not distinguish the wrong threshold from the missing rule. The system marked all 350 predictions verified and propagated that label to all 106 paths, including four erroneous paths. This is a critical false-assurance result.

Development calibration estimated 82/82 correct for the verified bin (lower bound 95.53%) and only one observation in the inferred bin. On evaluation, the raw empirical confidence of 1.0 had Brier loss 0.00857 and three incorrect high-confidence forecasts. Such a small calibration sample cannot support a 99% guarantee. The historical point estimate exceeded 99%, but its lower bound did not. Do not use those forecasts for authorization or ground-truth rewards.

## Partial observation, drift and post-hoc fix

The webhook and editor models abstained on all 16 and eight previously unobserved queries, respectively. At observed contexts the success distributions were tested on 20 fresh draws per context. Webhook Brier loss was 0.0402 over 960 draws in 48 contexts. Editor loss was 0.0744 over 480 draws in 24 contexts. Four and seven contexts showed contradictory outcomes. These estimates do not establish distribution transfer to new inputs. Fresh scoring draws were evaluator costs and never supplied to the learner.

In a versioned transfer-policy reversal, the store reused rule suggestions and cleared validation. Predictions improved from 17/25 to 25/25 after 15 observations. See raw/drift.json. This checks explicit version changes only.

**The current policy requires exact context support.** During recheck, forecasts before additional observations still matched 347/350, with zero unseen cells marked verified. When all initial candidates fail, the learner tries a bounded union of two scalar tests and checks the entire action history before accepting a replacement. The observed correction was held quantity at least two OR VIP, with the existing nonnegative inventory bound. The rule was synthesized from counterexamples. Subsequent challenges protect against stale reuse.

The repair run paid 313 acquisition probes plus 361 new confirmation probes, including eleven repeated after invalidation. All 350 then matched and all were supported. This is **in-sample confirmation after the blind test was opened**. It does not supersede 347/350. The only honest blind verified-coverage figure for the conservative policy on entirely new cells is zero. The targeted tests cover exact-cell gating, conditional effects, aggregate guards, contradiction, rollback and independent native agreement. See raw/posthoc.json and raw/tests-v2.txt.
