# Bounded reliability tests

Run `SD_BIN="$PWD/target/release/safedecisions" python3 scripts/phase8b_stress.py`.
See raw/stress.json. Two concurrent clients issued fifty independent plan requests
for the same read-only input. Every result contained the expected five actions.
One hundred seeded malformed inputs returned errors without observed panics.
Eight injected request fields were refused by the fixture client. All five
integration examples verified. The recovery example invalidated its first receipt.

A zero-budget search returned incomplete. The parent terminated and reaped a
long-running CLI process with SIGTERM, exit -15. This checks OS cancellation of
a standalone CLI, not cooperative library cancellation or cleanup on SIGKILL.
The long graph and exhaustive matching tests in raw/lib.txt exercise a 10,000-job
alternating path and all 512 three-by-three graphs.

This is a bounded smoke and regression workload. It does not establish leak-free
long-duration operation, arbitrary fuzz coverage, graceful out-of-memory behavior
or simultaneous writers to a live system. No hostile subprocess execution was
authorized by these examples. No broad isolation guarantee follows.
