# Scope of automatic inspection

The [reader](../../experimental/phase15/discover.py) takes one trusted disposable application root. It enumerates one bounded directory, resolves a target against available identities, then follows references from that target. It never receives the solution order. Inventory is capped at 96 entries and 12 entities. Regular reads reject nonlocal names, symlinks, hard links and bodies beyond 32 KiB. The database limit is 1 MiB. Results in [final.jsonl](raw/final.jsonl) include source file metadata and projected values.

| Domain | Observations and derivations | Unknown or excluded |
|---|---|---|
| Files | Inode, mode, length, revision time, enabled JSON values, include links, release and current symlink | Arbitrary directories, environment variable expansion, ACL reasoning, outside targets |
| Git | HEAD, branch list, four recent commits and changed paths, index membership, worktree status, conflicts and tracked unit references | Dependency meaning comes from unit includes. No inference of ownership, cherry-pick order or merge semantics from history alone |
| SQLite | Read-only schema, columns, primary keys, foreign keys, selected row, unique index membership, trigger detection, external links | Unknown triggers refused. No arbitrary SQL, large relational sampling, custom functions or live concurrent writes |
| Python | AST imports, a literal enable flag, exact allowed readiness function | No package installation, classes, dynamic imports, arbitrary call graph, tests or traceback interpretation |
| Service | Declared dependencies, readiness string, isolated port sentinel and state marker | A trusted local socket process validates availability during grading. No discovery of arbitrary processes, host ports or startup scripts |
| Cross-system | Named references link those formats. Foreign keys and import dependencies become preconditions | No distributed transaction or reliable discovery of undeclared dependencies |

A missing or unsupported fact raises an error or stops expansion. The current harness is fail-closed for the tested cases but some malformed data aborts a trial rather than producing a structured response. Permissions and preservation are imposed independently. No file content can add a capability.

Development and diagnostic runs exposed 18 false stops after Git status inspection refreshed metadata. Setting GIT_OPTIONAL_LOCKS=0 retained the exact comparison and removed the stops. The initial and corrected logs are [dev](raw/dev.jsonl), [dev2](raw/dev2.jsonl), [diag](raw/diag.jsonl) and [diag2](raw/diag2.jsonl).
