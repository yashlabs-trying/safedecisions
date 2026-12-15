# Computational Cost

## Experimental run cost

- **Full benchmark:** 36 envs × 7 budgets × 5 configs = **1,260 runs**, executed sequentially on CPU, total wall time **211.5 s** (under the 45-minute testing target). No GPU, runtime LLM calls, paid APIs, or external repository integrations.
- **Per-run computational cap:** 2.5 s wall timeout (matched across configurations). Timeouts are censored failures; 10 timeouts occurred across 1,260 runs.
- **Implementation time** was spent before the frozen run (commit `75b0fa4`). The repository does not instrument developer-hours automatically; benchmark execution time above is separate from implementation time (implementation wall time was not timer-logged and is not conflated with experiment runtime).
- **Evaluation cost:** every run executes an independent 1000-step truth trajectory (1,000 real environment transitions) plus 1,000 model rollout steps, included in total CPU below; 1,260,000 verification transitions total, equal for all configurations/budgets.

## CPU and wall by configuration (all 1,260 runs, including independent evaluation)

| Config | Runs | Total CPU (s) | Total wall (s) | Mean CPU/run (s) | Timeouts | Error records (KeyError + timeout) |
|---|---:|---:|---:|---:|---:|---:|
| A | 252 | 39.8 | 39.8 | 0.158 | 0 | 0 |
| B | 252 | 20.7 | 20.7 | 0.082 | 0 | 0 |
| C | 252 | 18.6 | 18.6 | 0.074 | 0 | 0 |
| D | 252 | 57.9 | 57.9 | 0.230 | 6 | 18 (12 KeyError + 6 timeout) |
| E | 252 | 73.7 | 73.8 | 0.292 | 4 | 16 (12 KeyError + 4 timeout) |

- D/E are 1.5–2× the CPU of A/B on average; E is ~27% more CPU than D overall and ~2× D at budget 500 (E has more hard-case experiments and fewer timeouts in some budgets). The total is still only 211.5 s sequential.
- B is the cheapest configuration because Phase20 aggressive falsification often exhausts its candidate probes early and uses fewer actions; C lowest because its partial model gates most actions and does less model fitting.
- 34 of 1,260 runs have an error record: 24 KeyError implementation exceptions (all D/E; mostly internal mode/modular/interacting worlds after deferred candidate fitting) and 10 RunTimeout records. These are retained as failures/censored runs, not dropped.

## Memory

- Process high-water RSS (macOS `resource.getrusage(RUSAGE_SELF).ru_maxrss`) peaked at approximately **56 MB** for the runner process. The raw `peak_memory_bytes` field in `phase21_results.json` multiplied macOS bytes by 1024 due a unit assumption; divide by 1024² for MiB (max ≈53–55 MiB). Memory is modest and CPU-first; no GPU memory.
- Largest per-run data structures: evidence/transition list up to 500 actions; candidate hypothesis expressions (compact AST tuples); no large neural models or external libraries.

## Compute breakdown by activity

| Config | Total discovery actions | Snapshots | Restores | Targeted experiment sequences | Hypothesis attempts (all budgets) | Candidate model constructions (all budgets) | Working model revisions |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 15,861 | 1,913 | 16,491 | 0 | 0 | 0 | 0 |
| B | 10,498 | 7,567 | 9,635 | 0 | 0 | 0 | 0 |
| C | 33,660 | 33,912 | 33,660 | 0 | 0 | 0 | 2,420 |
| D | 31,024 | 31,276 | 31,705 | 681 | 77,469 | 3,077 | 1,866 |
| E | 31,842 | 32,094 | 32,518 | 676 | 78,722 | 3,070 | 1,902 |

- Hypothesis attempts (~77–79k across all budgets) are mostly cheap logical-consistency eliminations of compact templates; expensive synthesis is restricted to the top consistent candidates (4 configured) and simple precondition filtering.
- Budget-500 successful-discovery medians: D 18 discoveries, 410 hypothesis attempts/run, 6 targeted experiments, 8 working revisions, 27.5 candidate model constructions; E 20 discoveries, 615 hypothesis attempts/run, 6 targeted experiments, 8 working revisions, 31.5 candidate constructions.
- Peak computational cost comes from model fitting/re-fitting on inconsistent candidates and hard previous-action/mode mechanisms; 2.5 s timeout intercepted 10 hard runs.

## Reproducibility / cost caveats

- Full raw results: `raw/phase21_results.json` (16 MB); summaries: `raw/phase21_summaries.json` (3.3 MB); all hypothesis attempts: `raw/hypothesis_attempts.jsonl.gz` (2.1 MB).
- The 1,260-run elapsed time can vary with CPU load; per-run timeout is wall-clock, so slower machines may censor more hard runs. The frozen code/manifest/hashes are in `raw/freeze.json` and `evidence/`.
- No production changes; Rust core unchanged and not modified; experimental latent models are executable via the documented Phase17 Python `LearnedWorldModel` representation and `compile_graph_ir()` serialization (Graph IR compilable flag recorded; native Rust driver not rebuilt/used for this experiment).
