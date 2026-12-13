# Source cost

The frozen candidate retains 13 Rust files, 139 public declarations by the Phase 8B inventory pattern, two direct and nine other locked crates. No new Rust flags, algorithm, caching layer, daemon or solver interface. Physical src lines rose from 6,932 to 7,002. Git changes in src add 84 and remove 14 lines. The separate Python supervisor and tests are additional code outside this count. See git diff --numstat afd11d6 a9b5028 and both inventory.json files. New support scripts are tracked in Git even if created after inventory.

The compiler now rejects ambiguous maps, enum members and actions. Search candidates share one counter including failed attempts and rollout. Mixed equality no longer casts the integer to a lossy float. Consumer validation avoids mutable Python imports. No supported algorithm removed. Integer bounds outside the supported interval, unbounded model sizes and duplicate names lose compatibility. The trusted developer harness remains separate from the guarded v2 transport.

Binary rose from 1,523,344 to 1,540,264 bytes. Clean release builds took 48.58 and 56.10 seconds in separate sessions. Median 15 help launches were 39.27 and 14.25 ms. Help returns the historic usage code 2. No steady-state daemon. Changes prioritize safety. No net source reduction or proven startup advantage.
