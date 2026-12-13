# Local v2 fixture contract

Use one trusted Linux host with a private temp root, Python 3.14, /usr/bin/git and an absolute trusted SD_BIN. The reference configuration and clean build commands are in BASELINE_REPRODUCTION.md. A minimal installation was tested in target/p9/install with the release executable and six Python files. From the repository in WSL run

```bash
mkdir -p target/p9/install
cp target/p9/rc target/p9/install/safedecisions
cp scripts/phase{8_world,8_run,8_service,8_cases,8b_client,9_client}.py target/p9/install/
cd target/p9/install
export SD_BIN="$PWD/safedecisions"
echo '{"version":2,"op":"capabilities"}' | python3 -E -s phase9_client.py
echo '{"version":2,"op":"qualify","example":"dependency"}' | python3 -E -s phase9_client.py
```

raw/install.jsonl records discovery, a verified Git example and a rejected request. The local candidate binary SHA-256 is 7b11511ceaac3f1a30400f59557440898563d63c412fffa96433235e4b95faf5. No server or automatic updates. See raw/cargo-sbom.json and raw/dependencies.json. Optional solver experiments require OR-Tools 9.15.6755 and its listed Python packages. The worker requires no solver.

The library boundary is phase9_client.submit(body_bytes, cancel=callable). Accept only a single UTF-8 object up to 4096 bytes, with unique exact keys. The only other request beyond discovery is qualify with example dependency, migration, configuration, deployment or recovery. Each selects a fixed goal of a compatible release preserving records in a newly created fixture. Authorization is the host allowing that example. No external paths or effects are supported. Planning, simulated transitions, replay checks, real actions and final verification run together. No caller-supplied receipt is authoritative.

Results carry integer version 2 and a status string. VERIFIED_SUCCESS means discovery succeeded or physical verification passed for qualify. BOUNDED_INFEASIBLE means no witness in the checked bounded model. SEARCH_EXHAUSTED means the search stopped short. UNSUPPORTED rejects the request. UNKNOWN is inconclusive. TIMEOUT, RESOURCE_EXHAUSTED and CANCELLED distinguish supervisory exits. STATE_CHANGED indicates invalidated evidence. EXECUTION_FAILURE and VERIFICATION_FAILURE mean worker or verification failure. PROVEN_INFEASIBLE is reserved for exact solver results and never inferred from timeout. The five examples do not exercise every status. Native research commands retain their historical JSON and exit codes. Unhandled internal errors can collapse to EXECUTION_FAILURE.

Success fields include algorithm, timings in milliseconds, planning_ms, verify_ms, expanded, transitions, operations, attempts, detected and evidence. Retry statistics describe the final solve. Sampled tree_rss_bytes, children, temp_bytes and wall_ms come from the supervisor. Operation timestamps are test-only and off by default. raw/pipeline.jsonl has 25 pairs with total elapsed 15,295 ms off versus 15,495 ms on, about 1.3% higher. The order was fixed and the difference can include noise. No additional external tracing option.
