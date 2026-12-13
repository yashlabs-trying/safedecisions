# Experimental simulation boundary

Use src/session.rs directly with a single immutably borrowed compiled Program. Session::new validates initial invariants, refuses unmodeled domains, and shares a scratch executor, initial state, cancellation flag, absolute deadline and work counter through all forks. observe returns a borrowed State. available checks permissions and preconditions. A permitted action can still fail an invariant. step applies simultaneous changes, reports predicted model reward, termination, invariants and goal truth, and commits only on success. reset restores the initial snapshot. fork shares immutable chunks. verify checks a complete suffix from the current state. Drop releases a branch. A session cannot import another session's state. A shared budget prevents multiplying work by resetting or forking.

One session permits at most 256 live branches including the root, 10 million charged operations and 10,000 actions per verification call. Memory, CPU and byte limits require external supervision. Checkpoints are cooperative. Cancelling a running expression or compiler mid-instruction is unsupported. Host code must not treat the noncryptographic state hash as an identity proof or receipt. No persistent cache exists. Rebuild on any domain, schema, compiler, semantics or policy change. Borrowing the immutable program binds in-memory reuse more tightly than a hash lookup. Record the SHA-256 of exact input bytes and the binary separately when retaining evidence. The version string identifies the package, not a unique build.

## Single-batch Python example

Build with `cargo build --offline --locked --release --example trajectory`. With the default target directory run this in a private working directory from the repository root.

```python
from pathlib import Path
import json, hashlib, subprocess
model = json.loads(Path("tasks/health_00.json").read_bytes())
request = dict(version=1, domain=model, prefix=[1], alternatives=[[0], [1], [2], [3]])
payload = json.dumps(request).encode()
digest = hashlib.sha256(payload).hexdigest()
p = subprocess.run(["target/release/examples/trajectory"], input=payload,
                   capture_output=True, check=True, timeout=10)
evidence = json.loads(p.stdout)
assert evidence["status"] == "VERIFIED_SUCCESS"
```

This host-only example takes one UTF-8 envelope on stdin and exits. No real operation or inference is exposed. Prefix effects are relative to the initial state and alternative effects relative to the shared divergence state. Effects are slot/value pairs. Each step includes action ID, pre/post hashes, immediate cost, modeled reward, observed invariant results in the model, goal truth and termination. Alternatives exclude prefix cost. Slot and action IDs are local to the exact domain. The bridge independently recomputes every transition with ReferenceExecutor. Disagreement or invalid transitions withhold the whole batch of rewards. No optimum is certified. The host must still reject uncertain real-world labels.

The example caps input at 1 MiB, branches at 64, total steps and post-compile action and slot counts at 4096, and output at 4 MiB. Counts checked after compilation or serialization cannot prevent earlier allocation. Only trusted local domains are suitable. TIMEOUT, CANCELLED and RESOURCE_EXHAUSTED are distinct session budget reasons. The batch has no external cancellation channel. UNSUPPORTED and UNKNOWN do not yield trajectories. SEARCH_EXHAUSTED pertains to search, which the trajectory example never invokes. No cheapRL repository change, native binding, training or permanent worker.
