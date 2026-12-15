# Attempt Efficiency

All cost categories are recorded separately; none are collapsed into a single "attempt" number.

- **Hypothesis attempts:** every latent explanation generated and checked (logical consistency check; fit-failed attempts are counted too). Exact per-attempt records are in `raw/hypothesis_attempts.jsonl.gz` (they include run id, family, params, initial values, action index, outcome, detail).
- **Environmental attempts:** `targeted_experiments` = number of distinct real-environment experiment sequences executed specifically for hypothesis elimination/validation (each consumes its sequence length in real actions).
- **Construction attempts:** `construction_revisions` = partial/working-model revisions before final independent validation (initial partial fits, affected-action refits, candidate adoptions/rollbacks).
- **Candidate model constructions:** separately counted speculative fits of consistent hypotheses (median 18–32 for successful budget-500 runs; larger than working-model revisions).
- **Real action executions:** all actual environment `execute()` calls, including exploration and targeted experiments, bounded by the nested budget.
- **Incorrect hypotheses eliminated:** attempts with outcome inconsistent, fit_failed, eliminated_by_evidence, eliminated_by_experiment, or eliminated_by_validation.

Unsuccessful runs are **censored at the budget limit** and remain in all success-rate denominators. Cost distributions below are over successful genuine-discoveries at that budget (minimum/median/maximum/p90 of action counts unless noted); budget-500 censored failures are counted separately.

## 1. Discovery success vs budget (censored at budget)

Genuine hidden discovery over 27 deterministic hidden environments (all splits):

| Budget | D success | D censored | E success | E censored |
|---:|---:|---:|---:|---:|
| 5 | 0/27 | 27 | 0/27 | 27 |
| 10 | 0/27 | 27 | 0/27 | 27 |
| 20 | 3/27 | 24 | 3/27 | 24 |
| 50 | 10/27 | 17 | 10/27 | 17 |
| 100 | 15/27 | 12 | 15/27 | 12 |
| 250 | 17/27 | 10 | 16/27 | 11 |
| 500 | 18/27 | 9 | **20/27** | 7 |

Strict 1000-step genuine successes (same denominator): D = 1/6/9/10/12 at 20/50/100/250/500; E = 1/6/9/10/13. E/14 held-out at 500 = 10/14 (80-step) and 7/14 (1000-step).

## 2. Attempt cost for successful discoveries

Columns: hypothesis attempts (all generated/checked), targeted environmental experiments, construction attempts (working model revisions), real actions at independent validation (first_validated action index), first contradiction, need-state recognition, first hypothesis generation, first validated. Min/median/max shown; D and E are identical through budget 100.

| Budget | Config | Gen. | Hyp attempts min/med/max | Env. targeted med (range) | Construction min/med/max | Real actions at validation min/med/max | First contradiction med | Need state med | First hypothesis med | First validated med |
|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|
| 20 | D | 3/27 | 140 / 409 / 410 | 3 (3–4) | 4 / 6 / 7 | 18 / 18 / 20 | 2 | 10 | 10 | 18 |
| 20 | E | 3/27 | 140 / 409 / 410 | 3 (3–4) | 4 / 6 / 7 | 18 / 18 / 20 | 2 | 10 | 10 | 18 |
| 50 | D | 10/27 | 140 / 410 / 816 | 4 (4–6) | 6 / 7 / 8 | 35 / 38 / 49 | 6 | 8 | 25 | 38 |
| 50 | E | 10/27 | 140 / 410 / 816 | 4 (4–6) | 6 / 7 / 8 | 35 / 38 / 49 | 6 | 8 | 25 | 38 |
| 100 | D | 15/27 | 140 / 408 / 825 | 4 (3–10) | 6 / 7 / 9 | 52 / 54 / 86 | 6 | 10 | 45 | 54 |
| 100 | E | 15/27 | 140 / 408 / 825 | 4 (3–10) | 6 / 7 / 9 | 52 / 54 / 86 | 6 | 10 | 45 | 54 |
| 250 | D | 17/27 | 140 / 409 / 1229 | 5 (3–14) | 6 / 7 / 16 | 52 / 58 / 200 | 8 | 12 | 45 | 58 |
| 250 | E | 16/27 | 140 / 409 / 1226 | 4 (3–13) | 6 / 7 / 11 | 52 / 56 / 167 | 7 | 11 | 45 | 56 |
| 500 | D | 18/27 | 140 / 410 / 2042 | 6 (3–19) | 6 / 8 / 15 | 52 / 59 / 442 | 10 | 12 | 45 | 59 |
| 500 | E | 20/27 | 140 / 615 / 2043 | 6 (3–20) | 6 / 8 / 20 | 52 / 70 / 442 | 12 | 12 | 45 | 70 |

At budget 500 the p90 real-action cost at validation is 386 (D) / 382 (E); p90 construction attempts p90 are 11 (D) / 15 (E); p90 targeted experiments are 11 (D) / 15 (E). The large maximum (442 actions) is a hard case (`p21_mode_dev_gate`), not the median.

## 3. Incorrect hypothesis burden

Hypothesis enumeration is the dominant attempt count: successful runs investigate a median of ~400–600 hypotheses, almost all of which are logically inconsistent with the observed evidence. Across all 36 envs at budget 500:

| Budget | Config | Hypothesis attempts (total) | Incorrect hypotheses eliminated | Targeted experiments (total) | Candidate model constructions (total) | Construction attempts (total) |
|---:|---|---:|---:|---:|---:|---:|
| 100 | D | 12,584 | 11,736 | 128 | 515 | 301 |
| 100 | E | 12,584 | 11,736 | 122 | 503 | 301 |
| 500 | D | 20,337 | 19,349 | 183 | 758 | 341 |
| 500 | E | 22,000 | 20,978 | 192 | 788 | 380 |

Budget-500 aggregate incorrect-hypothesis eliminations: D 19,349; E 20,978. At budget 100: D/E 11,736. These are cheap logical/consistency eliminations; model synthesis is only performed for the simplest few consistent candidates (4 configured; see architecture).

## 4. What the numbers mean

- **Real actions needed:** no discovery at 5–10 actions; first discoveries at 20 (18 median actions at validation), median ~38 at budget 50, ~54 at 100, ~58–70 at 250–500. A successful run often validates before using the whole budget (e.g., median 54 of 100 at budget 100).
- **Targeted experiments required:** typically 3–6 sequence experiments for a successful discovery; each sequence contains 2–4 real actions. The first 25–45 actions are systematic exploration (De Bruijn order 4) plus incremental partial model construction; hypothesis validation account for the remainder.
- **Model revisions:** typically 6–8 working revisions per discovery; rollbacks are rare among successful runs (median 0, p90 1).
- **Censored failures:** at budget 500, 9/27 (D) and 7/27 (E) deterministic hidden envs remain unsuccessful; failures are not excluded from success rates.
- **First events:** earliest contradiction is often detected very early (median 2–12 actions) while need-state recognition and first consistent hypothesis generation occur later (medians ~8–12 and ~10–45 actions respectively). Independent validation occurs around 18–70 actions for successful cases.
