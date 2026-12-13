# Resource boundaries and sustained simulation

raw/host.txt records read-only cgroup controls in WSL. Per-process limits and a sampled supervisor do not enforce a hard descendant memory, CPU, storage or PID ceiling. Strict aggregate containment is BLOCKED. Use trusted, exclusively owned disposable workspaces only. SQLite transactions and generation checks do not give atomicity across Git, files, databases and services. Reject shared writers. C01 and R01 remain partial.

The final run passed 41 envelope, 15 native and six isolation checks, plus 15 stress and ten limit probes. Expected failures include cancellations, timeouts and resource exhaustion. See raw/final/{security,native,isolation,stress,limits}.jsonl. The 105 drift tasks detected 120 scheduled changes, recovered 90 tasks and stopped 15 with STATE_CHANGED. In recovery.jsonl both modes produced 45 successes and five bounded negatives each. Local repair reused 30 plans and took a median 84.75 ms versus 98.41 for full planning. Neither result guarantees recovery against unscheduled writes.

Existing input and grounding limits, bounded search, session operation caps, deadlines and trajectory output caps apply at different boundaries. See CHEAPRL_INTERFACE.md. A search budget may return incomplete with termination budget. The CLI, worker and library do not implement a unified status enum. Never convert a budget stop, cancellation, timeout, unknown model or unsupported task into an infeasibility proof. Mid-expression cancellation and hard allocation limits for every phase remain unavailable.

## Two paced runs

| Run | Wall s | Episodes | CPU user + system s | Sampled RSS first → last KiB | GNU time peak KiB | Median reset ns | Median batch µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| Preliminary |3600.74|360000|4.70 + 0.34|3520 → 3568|7896|141|740|
| Final |1800.90|180100|2.60 + 0.16|3500 → 3604|8072|148|741|

These overlapped in wall time and ran alongside sequential heavy experiments. Each deliberately sleeps between batches of 100 health_00 episodes, about 100 episodes/s. This exercises long-lived state at low CPU usage. Only the preliminary build ran for one hour. No hour-long saturation test of the final build. The final first and last ten sampled batch medians were 771 and 630 µs. Batch p95 was 1300 µs and reset p95 was 250 ns. Final plan plus verification took a median 15.75 µs warm and 113.52 µs with recompilation. Sampled RSS plateaued. No evidence of continuing growth on this task.

examples/episodes.rs checks reset identity, reference agreement, parent isolation, verified and exhausted search, malformed JSON, rejected actions, cancellation, empty budgets and a 255-child fan-out with refusal at the next branch every batch. Each shared fan-out had 64 bytes of unique state payload excluding metadata. Both logs sampled six descriptors, no children and no entries in the private temporary directory. No assertion failures, unexpected exits or observed cleanup failures. This shallow workload does not qualify arbitrary deep trees or persistent external adapters. See raw/{,final/}episodes.jsonl, episodes-errors.txt and soak-time.txt.

Reproduce the one-hour protocol on the final build from the repository root in WSL after building the examples. Use an empty results directory.

```bash
export TMPDIR=$(mktemp -d)
(ulimit -v 524288; /usr/bin/time -v -o soak-time.txt timeout 3690 target/p10/episodes-final 3600 >episodes.jsonl 2>episodes-errors.txt)
rmdir "$TMPDIR"
```

The recorded final run used timeout 1890 and argument 1800. No host controls changed.
