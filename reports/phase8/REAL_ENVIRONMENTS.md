# Disposable engineering environments

Run from the repository root in Linux or WSL with Git, Python 3.14 and the locked Rust toolchain.
Build with `cargo build --release --locked` and export `SD_BIN="$PWD/target/release/safedecisions"`.
Run `python3 scripts/phase8_run.py` for the 13 development cases. Run
`python3 scripts/phase8_run.py --sealed` in a clean output directory for a replay.
The runner skips existing sealed result files. Keep them as first-run evidence.

* Git uses fast-import, eleven branches, a base of 50 commits, functional Python modules,
  independently selectable patches, and actual conflicting merges and cherry-picks.
  Recovery aborts an interrupted integration. Rollback installs version-one modules
  with forward commits. No arbitrary source conflict resolution or history rewrite.
* SQLite has ten linked source tables with composite order keys, foreign keys and unique
  identities. Explicit transactions stage invoices, link line items, repair codes,
  publish a unique index and compatibility view or reverse those changes. Fixtures can
  fail between commits and force a constraint failure inside a transaction.
* Configuration uses three separate files, interrupted updates, generated artifacts,
  optional backups and atomic per-file replacements. A separate consumer checks their
  joint behavior. There is no multi-file transaction.
* Five to seven local HTTP processes inherit bound loopback sockets. Each reads actual
  configuration and order data. Dependency checks, health faults, port reservations
  and capacity are finite local models. The verifier checks every endpoint's identity,
  release and exact invoice records. There is no remote availability guarantee.
* Cross-system fixtures require clean committed modules and a compatible database,
  generated files and service graph. The application reads committed module files,
  config and the live database. The verifier separately tests Git ancestry and executes
  the repository's application tests.

Only generated fixtures are trusted. The subprocess harness is not a sandbox or a
deployment API. All ports are ephemeral. Script paths, operations and target directories
are controlled by the harness. A digest is an observation, not an atomic lock.
No network model or remote service is required.

Source of record is `scripts/phase8_world.py`, `phase8_service.py` and `phase8_run.py`.
The latter translates observations to the existing Rust IR and invokes uniform-cost
search. Each allowed step must match its physical projection. Independent final checks
read Git history, source records, derived rows, live responses and on-disk files.
`python3 scripts/phase8_checks.py` rejected five deliberately corrupted final states
and checked staged and unstaged Git copy isolation. See `raw/negative_controls.json`.
