# Short soak only

raw/soak.jsonl records 30 serial requests spanning five fixed workers and 30 rejected malformed inputs. All 30 passed physical verification. Six included recovery. About 18.19 s total. The driver observed six descriptors and a stable 27,236 KiB lifetime RSS high-water mark after each request, with no direct children left. Peak sampled worker tree was 189,108,224 bytes including shared pages counted per process. Maximum observed descendants seven and temporary bytes 142,563. First ten median 448.06 ms, last ten 439.96 ms, overall p95 1,276.99 ms. Workloads differ substantially.

stress.jsonl and limits.jsonl separately exercise termination, cancellation and resource exhaustion. No queue or daemon is provided. Concurrent independent clients, long soak, true leak rate, restart after host failure and sustained load are UNTESTED. PARTIAL.
