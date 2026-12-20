# Phase 58 — Legal-action grammar and first constrained training pilot

## Headline
**The legal-action grammar fixed validity completely, but it did not make Qwen useful.** On identical 16 groups × 4 attempts from the two verified-reachable development subgoals (`after_goto_right` needs `d`; `after_goto_down` needs `r`), ordinary Qwen had only **11/64 valid outputs** and **1/64 reward**, while constrained Qwen had **64/64 valid outputs (100%)** but **0/64 reward**. Uniform random legal actions had **64/64 validity** and **1/64 reward**. The grammar is an interface fix; it produced no learning. Because all 16 constrained groups had equal reward, there was no non-zero GRPO advantage on this batch and no matched TRL-vs-CheapRL update/checkpoint comparison was completed.

## Method and grammar verification
- Same pinned Qwen2.5-0.5B-Instruct (`7ae557604adf67be50417f59c2c2f167def9a775`), same M5 16GB MPS stack, same compact public codes (`l,r,u,d,n,g,q,c<col-letter><row-letter>`), same official MARAProtocol interpreter and `phase57.adapter` parser, same seed1, same paired prefix states, same sampling settings (`T=0.9, top_p=0.95`, max5 ordinary tokens, max8 constrained tokens, EOS after complete action).
- Trie grammar built from tokenizations of every legal compact action for the current phase/grid; at each token only continuations of a legal action are allowed; EOS is allowed only at a terminal action. Logged emitted token IDs, decoded text, parser result, official action, reward and terminal status for every sample (`grammar_signal.json`).
- **All supported actions tested:** interactive 21×21 = 448 actions (incl. 441 clicks), planning 16×16 = 262 (256 clicks), planning 7×7 = 55 (49 clicks); every code was trie-terminal, parsed to the exact official text, and max action length was **2 tokens** (≤5). Boundary clicks and all legal codes pass.
- Scripted solvability remains verified from Phase57: compact `g,r,d` through exact parser and official interpreter gives reward1 in3 turns, under12-turn cap.

## Matched 16 groups × 4 sampling comparison
| Arm | Valid outputs /64 | Official actions sent | Official successes /64 attempts | Successes / official action | Mixed-reward groups /16 | Mean reward | Wall time (MPS) | Mean emitted tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ordinary Qwen | 11 (17.2%) | 11 | 1 (1.56%) | 1/11 = 9.09% | 1 | 0.015625 | 19.07 s | 5.0 |
| Grammar-constrained Qwen | **64 (100%)** | 64 | **0 (0.00%)** | 0/64 = 0% | **0** | 0.0000 | 18.33 s | 1.91 |
| Uniform legal-action control | 64 (100%) | 64 | 1 (1.56%) | 1/64 = 1.56% | 1 | 0.015625 | — | — |

Uniform breakdown: `after_goto_right` (needs `d`) **0/32**; `after_goto_down` (needs `r`) **1/32** (one chance hit). Constrained Qwen chose `click 1 11` (`cbl`) **47/64**, `quit` **4/64**, `click 0 10` 4/64, `click 1 1` 3/64, `click 0 6` 2/64, and only one `left`; it therefore emitted mostly legal but non-goal actions. Ordinary raw outputs included malformed strings such as `click c01b`, `click c0,a0`, `c<a:0>b`.

## Training / held-out status
- **Signal:** all 16 constrained groups were all-zero (0 mixed, 0 nonzero advantage). The ordinary and uniform controls each had only one mixed group (one lucky success), insufficient for a meaningful matched gradient/update comparison.
- **Easier verified-reachable development subgoal:** the BY4YK one-action subgoals are already the shortest verified-reachable development goals found; both were used. No easier official-goal subgoal was found/used, so no separate easier diagnostic batch is reported.
- **Conventional TRL vs CheapRL fixed-batch update:** not completed because the constrained fixed batch has zero reward variance; running an optimizer batch would compare zero advantages and cannot test learning. No loss/gradient parity numbers are claimed.
- **Checkpoint reload / held-out evaluation:** not run (no updated checkpoints); starting-model held-out success under the grammar is untrained and not claimed as learning. No paired wins/losses/ties.

## Bottleneck and next experiment
**Largest bottleneck is now reward/action relevance, not validity:** validity is 100% with the grammar, but constrained Qwen still chooses the same legal click most of the time and gets 0/64 on verified-reachable one-action goals. Before force-running updates, provide a development curriculum with genuinely mixed reward groups (e.g., additional verified-reachable short goals/state prefixes, or dense but officially verified progress rewards), then collect enough groups with success+failure. Only after mixed groups exist should we run fixed-batch TRL-vs-CheapRL loss/gradient parity, save/reload checkpoints, and evaluate starting vs updated models under the grammar on held-out goals.

Artifacts: `phase58/grammar.py`, `phase58/measure_grammar.py`, `reports/phase58-legal-action-rl/grammar_signal.json`, `freeze.json`. Raw model outputs/tokens/parser results/rewards for all 64+64+64 samples are inside `grammar_signal.json`. Local branch `research/phase58-legal-action-rl` from `c88c12e`; no paid API/GPU; branch committed locally.
