# Time attribution

raw/scale.jsonl alternates executable order with five cold launches each. The 108,945,975 byte dense 500 fixture took 767.84 ms median vs 663.07 ms previously, 15.8% higher. Ranges 667–835 vs 633–830 ms. Each of five paired RC runs was slower. This is a regression for this session. No sustained speedup.

The five largest identifiable costs in the dense path were Python generation and pretty printing (9,111 ms once, outside native elapsed), JSON reading and parsing (598.84 ms), projection including teardown and compilation (93.63 ms), shape selection including matching (36.26 ms), and process launch (14.25 ms median separate help sample). These are overlapping or separate measurements and must not be summed. Actual matching and ordering took 1.04 ms inside selection. Verification took 0.47 ms. RSS median 335,000 KiB. Additional validation and bounded reading changed load behavior. The exact causal split needs further profiling. No post-freeze tuning.

raw/pipeline.jsonl has 50 real fixture executions, median internal planning 0.030 ms, replay verification 0.009 ms. Direct runner durations include setup, extraction, live checks, actions and cleanup. engineering.jsonl records setup, planning and physical verification separately. No independent extraction, pure action, or incremental grounding timers. Recovery is measured separately in drift.jsonl. See raw/summary.json for sample ranges and p95 for groups of at least 20. GNU time CPU counters are quantized. A reading of zero on small jobs is below resolution.

raw/bench-base.json and bench-rc.json use 7 repetitions of 2,000 heal transitions in health_00. Reported throughput fell from 3.50M/s to 2.80M/s in a short separate microbenchmark. No claim of general performance consistency.
