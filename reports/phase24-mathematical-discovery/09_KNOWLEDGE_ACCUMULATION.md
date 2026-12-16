# Knowledge Accumulation Curriculum Experiment
## Setup
Separate curriculum generated before evaluation (`phase24/curriculum24.py`): 100 training environments across 10 familiar mechanism families with varied parameters/initial conditions, and 20 independent held-out environments (10 familiar-mechanism unseen-parameter variants + 10 unseen composition variants; zero identical train/holdout specs verified in manifest). Held-out includes 18 hidden-scope and 2 observable controls. Every checkpoint evaluates a frozen snapshot with isolated per-environment memory copies, so evaluation-time writes cannot contaminate later held-out envs. Checkpoints: 0, 10, 25, 50, 100 previous training environments. Methods: A_empty (no memory), B_cache (simple parameterized cache), C_memory (persistent mechanism memory), D_memory_adversarial (persistent memory + transfer protection config I). Training budget 80 actions, heldout evaluation budget 100 actions, timeout 2 s. Training runs: 300 (3 memory methods ×100 envs) plus heldout evaluations (4 methods ×5 checkpoints ×20 envs =400); ~85.9 s total.

## Held-out results by checkpoint (genuine hidden completion / hidden; construction / all)
| Checkpoint | Method | Hidden discovery / hidden | Construction / all | Accuracy % | Coverage % | Hallucination % | Timeouts |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | A_empty | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 10 | A_empty | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 25 | A_empty | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 50 | A_empty | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 100 | A_empty | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 0 | B_cache | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 10 | B_cache | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 25 | B_cache | 2/18 | 8/20 | 72.1 | 78.7 | 8.4 | 0 |
| 50 | B_cache | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 100 | B_cache | 2/18 | 8/20 | 72.1 | 78.7 | 8.4 | 0 |
| 0 | C_memory | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 10 | C_memory | 3/18 | 9/20 | 72.9 | 83.7 | 12.9 | 0 |
| 25 | C_memory | 3/18 | 9/20 | 72.9 | 78.7 | 7.38 | 0 |
| 50 | C_memory | 2/18 | 8/20 | 72.1 | 78.7 | 8.4 | 0 |
| 100 | C_memory | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 0 | D_memory_adversarial | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 10 | D_memory_adversarial | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 25 | D_memory_adversarial | 2/18 | 8/20 | 72.1 | 78.7 | 8.4 | 0 |
| 50 | D_memory_adversarial | 2/18 | 8/20 | 72.1 | 83.7 | 13.86 | 0 |
| 100 | D_memory_adversarial | 2/18 | 8/20 | 72.1 | 78.7 | 8.4 | 0 |

## Observations
- **No progressive improvement:** A_empty is constant 2/18 hidden, 8/20 construction. B_cache constant. C_memory shows a transient +1 hidden discovery and +1 construction at checkpoints 10 and 25 (3/18; 9/20) that disappears by 50 and 100. D_memory_adversarial is flat 2/18; 8/20 at all checkpoints. Accuracy: A 72.1% at every checkpoint; B/C/D 72.1% at 0 and 72.9% at 10/25 for C only, then 72.1% at 50/100; no monotonic trend. Hallucination ranges 7.38–13.86% without consistent improvement; coverage 78.7–83.7% fluctuates with uncertainty/abstention copies. Wall time flat (~2.1–2.3 s per 20-env eval). Training real actions 8,000 per method, validated latent 40–41/100, timeouts 0.
- Memory grows: C_memory training final stats: 48 writes, 147 retrievals/challenges, 22 accepted-evidence events, 18 rejected, 4 promotions, 3 revocations; D_adversarial: 48 writes, 87 retrievals/challenges, 11 accepted, 6 rejected, 3 promotions, 6 revocations; B_cache: 7 cached families, 87 retrievals, 11 accepted, 6 evicted. Final snapshot sizes 35–126 KB. Despite this growth, heldout scores at 100 previous environments are identical to empty memory.
- **Discovery efficiency/construction cost:** no reduction; heldout budget still consumes 100 actions/env; memory retrieval adds challenges and can consume validation actions. Construction success, hidden discovery and rule recovery do not improve monotonically. Memory retention (persistent stores survive) is proven, but beneficial accumulation is **UNPROVEN/NOT OBSERVED**.
- The transient C +1 at 10/25 envs with n=18 hidden is small and non-monotonic; treat it as NO demonstrated accumulation, not as success.

## Conclusion
Phase 24 makes persistent mathematical memory functional and independently testable, but the mandatory claim "simulator becomes more capable through experience" is **not supported** by this curriculum.
