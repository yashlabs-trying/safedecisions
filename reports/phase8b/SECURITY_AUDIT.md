# Trust boundary and security findings

This review covers trusted local model files and disposable, single-owner test
fixtures. The Rust planner simulates data. It does not run Git, shell commands
or database migrations. The example client takes no command, supplied file
path, receipt or replacement plan. Host configuration, the executable and the
Python environment must be trusted.

* src/ir.rs:16–182 rejects unknown fields, including misspelled permissions.
  src/compile.rs:1435–1610 uses overflow-safe range width and refuses negative
  or nonfinite costs. Ambiguous labels are rejected at 781–792.
* src/expr.rs:105–269 bounds recursive nesting and flat input tokens and avoids
  splitting a multibyte character during operator lookup. src/value.rs:34–63
  and 162–183 reject nonfinite real values, out-of-range integer conversions
  and overflowing signed division and remainder.
* src/verify.rs:109–213 and 378–514 fix three reproduced false SAFE results.
  scripts/phase8_run.py:95–160 checks unchanged repository consumer blobs and
  database constraint structure independently.
* scripts/phase8_world.py:71–116 uses fixed Git commands, a minimal environment
  and disabled hooks in generated repos. Database values are bound and table
  identifiers come from fixed constants. Service processes use inherited sockets,
  loopback and a bounded wait for termination. Files use same-directory replace.
* scripts/phase8b_client.py accepts only fixed examples. The benchmark harness
  and prior model-provider experiments are not hardened external execution APIs.

Threats remaining include unbounded aggregate input size and search memory,
subprocess or parent crashes, hostile filesystems, races without a global lock
and incomplete present-day dependency advisory coverage. No process sandbox,
OS-level tenant separation, secret management layer or durable distributed
transaction is supplied. Keep arbitrary input execution disabled outside a
separate controlled environment. The project is not cleared for unattended or
multi-tenant use. Evidence is limited to the issue ledger, raw probes, tests
and the finite negative controls.
