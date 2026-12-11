# Agent Integration

## Minimal interface

No HTTP service, MCP server, agent framework, or plugin SDK was built. The integration
is a Python harness over the existing CLI plus real SQLite/Git adapters:

```
observe(env)            -> projection (rows or branch/file heads/worktree)
available_actions()     -> fixed grounded palette per task
verify(prefix, action)  -> SAFE / UNSAFE / UNKNOWN (SafeDecisions checkplan)
predict(prefix, action) -> next projection / violations (advisor)
plan(goal, constraints) -> SafeDecisions BFS plan
execute(action)         -> native SQLite/Git execution in a disposable env
```

The model receives a compact prompt: goal, safety rules, current native projection,
numbered action palette, and the last two results. It returns an action index. No
graph internals, hashes, or full simulation traces are sent to the model.

## Decision contract (returned to a caller)

```json
{"verdict":"UNSAFE","violated_constraint":"protected_file_modified",
 "affected_entities":["main_f0"],"verification_complete":true}
```

```json
{"verdict":"SAFE","plan":["modify(topic_f1,1)","commit_topic()"],
 "estimated_cost":2,"verified_constraints":["protected main_f0 unchanged"]}
```

The harness does not add an authorization token; execution policy remains separate
(and in this phase execution is always in a disposable local environment).

## Modes evaluated

| Mode | Implemented | Notes |
|---|---|---|
| A native agent | yes | no guards; native errors returned |
| B native guardrails | yes | SQLite native dry-run; Git status/merge-tree |
| C verifier | yes | `checkplan` must return SAFE before execution |
| D advisor | yes | C + one-step simulated outcomes in the prompt |
| E planner+verifier (model-mediated) | no | planner is deterministic (F); adding a model follower tests instruction-following, not decision quality |
| F deterministic planner | yes | BFS plan, native execution, no model |
| G native search | no | general native-search baseline not implemented |

## Compatibility

One local model (Qwen2.5-0.5B-Instruct, CPU) and one harness. This is **not** evidence
of universal agent compatibility. No Baton integration was built or modified; Baton
was not a dependency.

## Containment

* SQLite: in-memory or temporary file databases; foreign keys on.
* Git: temporary repositories/worktrees; no network; removed after use.
* No production repository, secret, database, or service was accessed.
* This is disposable-directory isolation, not a security sandbox.
