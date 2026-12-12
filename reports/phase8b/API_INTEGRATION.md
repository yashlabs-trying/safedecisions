# Supported local integration

Linux or WSL with Rust, Git and Python 3.14. Build with
`cargo build --release --locked` and set
`export SD_BIN="$PWD/target/release/safedecisions"`. Use --offline when dependencies
are cached. No server, model, account or solver is needed for the examples.

## Native planning

```sh
"$SD_BIN" compile examples/inference_scaling.json --json
"$SD_BIN" plan examples/inference_scaling.json --goal 'true' --algo bfs --budget 100
"$SD_BIN" verify examples/inference_scaling.json --action 'scale(api,1)'
"$SD_BIN" compare examples/inference_scaling.json --actions 'scale(api,1);scale(api,3)' --horizon 2
```

Use version 1 and validated finite entities. See src/ir.rs:16–182 for all fields.
Unknown fields fail. Inputs using category and schema_version remain accepted.
Permission guards are separate from preconditions. Unmodeled effects lead to
UNKNOWN. Check found, termination, complete, action_ids, plan_verification and
the independent goal before acting. IDs are local to a specific input. The native
CLI plans and verifies modeled operations. It has no arbitrary command runner.

## Bounded fixture client

```sh
echo '{"version":1,"op":"capabilities"}' | python3 scripts/phase8b_client.py
echo '{"version":1,"op":"qualify","example":"dependency"}' | python3 scripts/phase8b_client.py
echo '{"version":1,"op":"qualify","example":"migration"}' | python3 scripts/phase8b_client.py
echo '{"version":1,"op":"qualify","example":"configuration"}' | python3 scripts/phase8b_client.py
echo '{"version":1,"op":"qualify","example":"deployment"}' | python3 scripts/phase8b_client.py
echo '{"version":1,"op":"qualify","example":"recovery"}' | python3 scripts/phase8b_client.py
```

scripts/phase8b_client.py:14–57 binds examples on the host. The JSON response
includes status, plan, cost, preconditions, assumptions, stale-state indicator,
timings and concise evidence. The CLI accepts one request up to 4096 bytes and
sets a 45-second alarm. It refuses fabricated permissions, paths, actions or
receipt fields. Receipts are internal. A stale observation permits one new plan.
The client always works in a generated temporary directory. Do not supply external
repositories, privileged environment settings or production credentials.

The separate optional solver uses `python3 scripts/phase8_allocate.py` with a
JSON object on stdin, for example `{"cost":[[0,2],[3,1]],"capacity":[1,1]}`.
It requires OR-Tools 9.15.6755. General translation, provider authentication
and host-independent autonomous execution are not supported. Error scopes and
recovery behavior are documented in FAILURE_RECOVERY.md.
