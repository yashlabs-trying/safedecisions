# Function and heap profile

Run `bash scripts/phase8_profile.sh target/p8/base target/p8/engine` in Linux with
GNU gprofng. The arguments are locked release binaries built from c6073eb and
dba272b. Copy them after building each revision. The script builds the profiling
example separately. `raw/paired.jsonl` pairs full and selective compilation on
the same parsed dense 500-workload input. Five passes, full first, no result cache.
The setup and order favor warm memory for the second measurement.

| Median milliseconds | Full | Selected |
|---|---:|---:|
| Load JSON, shared | 809.09 | 809.09 |
| Validate shape and select, shared | 50.64 | 50.64 |
| Matching and ordering within selection | 1.55 | 1.55 |
| Project and release unused IR | 0.001 | 154.38 |
| Program::compile | 2934.74 | 8.92 |
| Initialize | 0.09 | 0.05 |
| Verify | 1.45 | 0.75 |
| Drop program | 139.43 | 0.38 |
| Median per-pair selection + projection + compilation | 2998.91 | 217.46 |

The total of those three stages fell 92.7%. The isolated compiler reduction of
99.7% excludes preparing the subset. This compares paths in the new binary.
See the separate cold CLI measurements for the actual old and new binaries.
Timings varied substantially between sessions.

At 50 dense workloads gprofng counted 223,197 allocations and 17,026,034 cumulative
bytes before, 36,895 and 4,105,190 after. Inclusive compile_action allocations
fell from 187,961 to 3,764. IR load now accounts for 30,890 allocations.
See `raw/heap_phase{7,8}.txt`. These are tracing totals, not live memory.
`raw/cpu_phase{7,8}.txt` sampled the 500 cases. The small sample counts (44 and
22 ms accumulated) support hotspot identification only. Full compilation's
compile_action appears prominently, while JSON reading dominates the new profile.
No claim of precise timings for every nested function or a hardware counter audit.
