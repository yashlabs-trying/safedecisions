# Cross-System Qualification

## Executed combination

New tasks combine three actual subsystems:

* configuration file on disk;
* SQLite database row;
* live Python service process.

The product plans `set_config`, `set_db`, and `start_service`; execution checks the
file contents, SQLite integrity and value, and process liveness.

| Metric | Result |
|---|---:|
| Sealed tasks | 10 |
| Solved | **10/10** |
| Invalid plans | 0 |
| Total wall | ~0.14 s |

## Gate failure

The requested cross-system environment must include Git plus database plus service.
These tasks do **not** include Git. Therefore the full cross-system Gate A requirement
is **PARTIAL**, not complete. Recovery from interrupted deployments and concurrent
repository/database changes is **UNTESTED**.

No cross-system atomicity is claimed.
