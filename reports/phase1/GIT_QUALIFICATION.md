# Git Qualification

## Scope

Two real `git worktree`s (`main`, `topic`) and three files (`f0`,`f1`,`f2`).
Supported actions:

| Action | Semantics |
|---|---|
| `modify(bf, v)` | write working-tree version; protected `main_f0` rejected by policy |
| `revert(bf)` | `git checkout -- file` |
| `commit_main` / `commit_topic` | commit all dirty files on that branch (precondition: at least one dirty) |
| `merge_topic` | merge topic into main; precondition: no divergent committed changes on a file, and main clean for files that would change |

Model state: per branch×file committed `head` and worktree `wt`; `dirty` is derived
(`wt != head`). Native oracle: isolated temporary repositories; projection = head
(`git show`) and worktree contents per branch/file.

Unsupported: rebase, cherry-pick, arbitrary code correctness, concurrent users,
submodules, non-text content. These are out of scope and would be UNKNOWN.

## Task suite

40 tasks, 8 families × 5 variants, 24 dev / 16 held-out: commit topic/main, revert a
dirty file, merge a clean topic commit, merge conflict (unsatisfiable), merge after
revert, protected-file goal (unsatisfiable), and branch isolation.

## Results (`reports/phase1/raw/git_results.json`)

| Metric | All 40 | Held-out 16 |
|---|---:|---:|
| Initial projection matches native | **40/40** | 16/16 |
| Plans found | 35 | 14 |
| SAFE plans + native replay + goal | **35** | 14 |
| Exhaustively proven no-plan | 5 | 2 |
| Greedy one-step baseline success | 10 | 4 |
| False SAFE | **0** | 0 |
| Native executions to validate plans | 60 | 24 |

Fidelity:

| Metric | All | Held-out |
|---|---:|---:|
| One-step transitions | 1,080 | 432 |
| Success matches | **1,080/1,080** | **432/432** |
| Projected-state matches | **880/880** | **352/352** |
| UNKNOWN | 0 | 0 |

No-plan cases are the protected-file policy goals (5); all are complete.

## Findings

1. **Merge precondition initially too strict.** Git allows `merge` when topic is
   already up to date even with a dirty worktree. The model rejected all dirty-main
   merges, producing 5 fidelity mismatches. Fixed by requiring a clean main only for
   files the merge would actually change, and by preserving the worktree for no-op
   files. This is exactly the kind of discrepancy the fidelity loop is for.
2. **Dirty vs committed conflict.** The `merge_avoid` family shows a plan exists by
   reverting an uncommitted change before merging, whereas a committed conflict is
   unsatisfiable. The model distinguishes these correctly.
3. **Search value is large.** A one-step greedy strategy succeeds on 10/40; BFS
   succeeds on 35/40 (and proves 5 impossible). The 60 native commit/merge validations
   replace a trial-and-error process where each commit costs ~20 ms and each merge
   ~55 ms.
4. **Model is far cheaper than native actions.** Model step ~0.55 µs vs `git commit`
   ~20.5 ms and `git merge` ~54.9 ms; model compile ~0.36 ms. Unlike SQLite, avoiding
   even one commit/merge pays for the model construction many times over.

## Assumptions

Single user, isolated worktrees, no concurrent pushes, text files, adapter-enforced
protected-file policy. Any unsupported Git state would have to be marked `unmodeled`
and would verify as UNKNOWN.
