# Replay instructions

Base 1bc6f4c7bccefbc4c4e7b4ab4f3ce9b7b6836c47. Manifest and grader freeze 998351009038c8fa8f6cb6e8471b221607bfd0be. Policy and treatment freeze 234ca0489bd363267b65a2a4b89fa3e89ad82281. Subsequent analysis added archive checks and removed an unused import. [Manifest](raw/manifest.json) SHA-256 with LF endings is 24fb71c132527387e711bcb3c363a54c826b709bdc28f06d71dbb3542a100872. The SHA-256 inventory of previous reports and code is in [baseline hashes](raw/baseline_hashes.json). Use Git with LF checkout for hash checks.

Use Linux or WSL on a private host. This run used Python 3.14.4, Git 2.53.0, rustc 1.100.1, GNU time, local Git history and offline cargo dependencies. Follow [the prior recipe](../phase13/REPRODUCE.md) for the target/p10 kernel, Phase 11 binaries, native bridge, target/p12/qwen.gguf and runtime.tgz. The [local Qwen quantization](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) including tokenizer is fixed at 91cad51170dc346986eccefdc2dd33a9da36ead9 and SHA-256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. The [llama.cpp CPU release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) is pinned by the Phase 13 launcher. SHA-256 for its archive is 9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b. Staging uses temporary directories. Provide ample temporary space or use a dedicated disposable filesystem. Nothing needs a paid endpoint.

## Existing evidence

Run at the repository root with assertions enabled. The first command regenerates derived tables. The second verifies receipts, transitions and regressions.

```bash
python3 experimental/phase14/review.py
python3 experimental/phase14/verify.py
```

## Fresh run

Use a separate disposable checkout with an initially empty Phase 14 raw directory. Keep earlier reports and artifacts. Main checkpoints resume on complete trial identities. Never mix different revisions. Historical pilot task zero remains in the 63-task sample exactly once. The fresh pilot uses development task zero. Use the archived dev and diag diagnostics for the pre-repair pass. To reconstruct that pass in an isolated scratch copy only, temporarily remove the explicit two negative-disjunction alternatives in compile_goal, run study.py dev and study.py diag, then restore the frozen policy for the following steps.

```bash
set -euo pipefail
D=experimental/phase14
P=reports/phase14/raw
mkdir -p "$P"
/usr/bin/time -v -o "$P/pilot.time" bash "$D/run.sh" history pilot
/usr/bin/time -v -o "$P/history.time" bash "$D/run.sh" history
python3 "$D/cases.py"
python3 "$D/study.py" dev2 >"$P/dev2.txt"
python3 "$D/study.py" diag2 >"$P/diag2.txt"
/usr/bin/time -v -o "$P/patch_pilot.time" bash "$D/run.sh" qualify pilot
/usr/bin/time -v -o "$P/qualification.time" bash "$D/run.sh" qualify
python3 "$D/challenges.py" >"$P/security.txt"
python3 "$D/warm.py"
bash "$D/regress.sh"
python3 "$D/review.py"
python3 "$D/verify.py"
```

The measured run overlapped historical interventions with the fresh pilot and ran supplemental transfer and warm controls during local inference. Core regressions started after inference exited. The serial recipe minimizes contention. The launcher stages to WSL temporary storage, binds loopback only, uses one CPU server per run, four inference threads, context 2048, seed 17, temperature zero, no GPU, no prompt cache, a 90-second request timeout and an 18,000-second batch deadline. The constrained client enforces a 120,000-token maximum per call ledger. The free-output control is a fixed 20 requests at five generated tokens or fewer each. Stage files include measured launch and shutdown. No weights, temporary applications or executable binaries are committed.
