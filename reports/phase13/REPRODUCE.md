# Local reproduction

Use a disposable copy with Git history, Linux or WSL, Python 3.14, Git, GNU time, coreutils, offline Rust dependencies and the existing release artifacts. Run at the final evidence commit. For a fresh run use an empty reports/phase13/raw directory in that copy. For archive checks leave it intact and run only the final audit. Do not combine resumed outputs from different manifests.

Starting point 804474aebf0df81630a8d5de63a89d2fc7b2bdb9. Historical discovery 8bce713e01856ec39e5b335d9061b16c45ecd02f. Repaired Phase 12 770eee0c8e1b415d78f7a7f05cbdfec11e4848ec. Stable Rust bdcb0d38477ffb9891f30af1ea93fe3a4632781c. Primary study freeze e816cf0937285aa78fe415740ac27529e5ae194d. Later scripts audit the frozen trials. The launcher checks the model after staging to local storage to avoid a second slow mounted-drive read.

Follow [Phase 11](../phase11/REPRODUCE.md) and [Phase 12](../phase12/REPRODUCE.md) for target/p11 binaries, target/p12/native, the exact Qwen GGUF including tokenizer and llama.cpp b13171 runtime archive. Use the original Phase 10 kernel in target/p10/kernel (release example kernel from the Phase 10 revision). Binary hashes and host details are in [baseline](raw/baseline.txt). Local models and executables are excluded from Git.

```bash
set -euo pipefail
D=experimental/phase13
P=reports/phase13/raw
mkdir -p "$P"
bash "$D/baseline.sh" >"$P/baseline.txt" 2>&1
python3 "$D/history.py"
bash "$D/repeat.sh"
python3 "$D/matched.py"
python3 "$D/fixtures13.py"
python3 "$D/bench.py" dev
python3 "$D/bench.py" cal
bash "$D/model.sh" pilot
python3 "$D/bench.py" final
python3 "$D/checks.py" >"$P/checks.txt" 2>&1
/usr/bin/time -v -o "$P/agent.time" bash "$D/model.sh"
bash "$D/control.sh"
python3 "$D/repairs.py"
python3 "$D/analyze.py" >"$P/analysis.txt"
python3 "$D/audit.py" agents
```

Actual execution overlapped some release builds, dry runs and fixture measurements. The serial recipe reduces contention. The pilot used a separate request. Baseline checks and historical replay started before feature work. Sealed scoring began after freezing. The checks use Python assertions, so do not use optimized Python. Trial checkpoints are complete environments and completed agent requests. A crash after inference but before its result is persisted may require a new clean timing run. Server startup checks, model checksums, CPU-only execution, loopback binding, single sequence, four threads, 2,048-token context and a 9,000-second outer inference limit are in model.sh. Use a trusted private host. No cloud resources, production services or credentials are needed.
