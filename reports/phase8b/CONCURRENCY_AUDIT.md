# Concurrency and state drift

scripts/phase8_world.py:267–307 observes supported state and hashes the projection,
root files, Git refs, staged entries, worktree contents and port bindings. The
runner in scripts/phase8_run.py:204–268 keeps the chosen plan and observation
inside one invocation. It checks before execution, allows one replan and compares
each observed update against its predicted effect. No caller-provided receipt
is accepted. Receipts are unkeyed observations. They do not authorize execution.

Replaying the frozen fifty cases invalidated seven original fingerprints in cases
8, 19, 29, 36, 44, 45 and 47. All seven passed after replanning. The additional
100 recovery trials in raw/recovery.jsonl all changed fingerprints and produced
90 verified recoveries and ten bounded no-plan outcomes. Localized repair retained
or shortened 30 plans. It fell back in twenty cases.

The database event now adjusts the expected value of only the scheduled row,
rather than refreshing the whole reference table from a mutable database.
SQLite transactions, exclusive temporary files and individual file replacements
have local scope. Git, SQLite, files and HTTP do not commit together. External
changes between a check and use, ABA changes, links, file metadata, nested trees
and noncooperative writers are not covered by one lock. Hostile shared roots and
simultaneous writes to one application remain unsupported.
