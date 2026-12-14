"""Test L: SafeDecisions Graph IR compatibility proof of concept."""
from __future__ import annotations

import json
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamResourceEnv,
    ToggleCounterEnv,
)
from harness.core import canonical, model_from_dict, model_stats, model_to_dict

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
L_MODELS = ROOT / "learned_models" / "L"
BIN = Path("/Users/harshvardhansinghshekhawat/reality-qual-20261214/safedecisions-eval/target/release/safedecisions")


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def nested_if(var, pairs, default):
    # pairs: list of (value, expression_string)
    expr = str(default)
    for val, res in reversed(pairs):
        expr = f"if {var} == {val} then {res} else {expr}"
    return expr


def translate_mealy(model, source_name):
    model.compute_prefixes()
    states = [model.initial_state] + [s for s in model.states if s is not model.initial_state]
    idx = {s: i for i, s in enumerate(states)}
    alphabet = list(model.get_input_alphabet())
    outputs = sorted({s.output_fun[a] for s in states for a in alphabet if a in s.output_fun})
    out_id = {o: i for i, o in enumerate(outputs)}
    action_map = {f"a{i}": a for i, a in enumerate(alphabet)}
    actions = []
    for i, a in enumerate(alphabet):
        q_pairs = []
        obs_pairs = []
        for new_i, s in enumerate(states):
            if a not in s.transitions:
                continue
            tgt = idx[s.transitions[a]]
            q_pairs.append((new_i, str(tgt)))
            obs_pairs.append((new_i, str(out_id[s.output_fun[a]])))
        q_expr = nested_if("q", q_pairs, 0)
        obs_expr = nested_if("q", obs_pairs, 0)
        actions.append({
            "name": f"a{i}", "params": [], "pre": [], "requires": [],
            "effects": [
                {"target": "q", "value": q_expr},
                {"target": "obs", "value": obs_expr},
            ],
            "description": f"grounded symbol: {a}",
        })
    meta = {
        "source": f"AALpy Mealy model {source_name}",
        "action_symbols": action_map,
        "output_ids": {str(v): k for k, v in out_id.items()},
        "action_label_format": "aN()",
        "semantics": "Mealy transition/output encoded as simultaneous state updates over pre-state q",
    }
    spec = {
        "name": f"aalpy_{source_name}",
        "version": 1,
        "description": json.dumps(meta, sort_keys=True),
        "variables": [
            {"name": "q", "kind": "state", "type": "int", "default": 0, "init": "0",
             "min": 0, "max": len(states) - 1, "provenance": "learned-aalpy",
             "description": "AALpy hypothesis state index"},
            {"name": "obs", "kind": "state", "type": "int", "default": 0,
             "min": 0, "max": max(0, len(outputs) - 1), "provenance": "learned-aalpy",
             "description": "AALpy observable output id"},
        ],
        "actions": actions,
        "rules": [], "invariants": [], "terminations": [], "horizon": 0,
    }
    return spec, meta, idx, out_id


def run_bin(args, timeout=10):
    try:
        p = subprocess.run([str(BIN), *args], capture_output=True, text=True, timeout=timeout)
        return {"returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "timed_out": False}
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True}


def verify(spec, meta, model, env, idx, out_id, seed=17, prefixes=8, seq_len=12):
    L_MODELS.mkdir(parents=True, exist_ok=True)
    path = L_MODELS / f"{spec['name']}.json"
    path.write_text(json.dumps(spec, indent=1, sort_keys=True) + "\n")
    comp = run_bin(["compile", str(path)])
    if comp["returncode"] != 0:
        return {"compiled": False, "compile_stderr": comp["stderr"][-1000:], "spec_bytes": path.stat().st_size}
    inv_action = {v: k for k, v in meta["action_symbols"].items()}
    rng = random.Random(seed)
    alphabet = list(model.get_input_alphabet())
    sequence = [rng.choice(alphabet) for _ in range(seq_len)]
    # original model outputs and states per prefix
    model.reset_to_initial()
    model_states = [0]
    model_obs = [0]
    model_out_strs = []
    for a in sequence:
        out = model.step(a)
        model_out_strs.append(out)
        model_states.append(idx[model.current_state])
        model_obs.append(out_id[out])
    env_out_strs = []
    env.reset_counters(); env.reset()
    for a in sequence:
        env_out_strs.append(canonical(env.step(a)))
    model_vs_env_outputs = sum(1 for m, e in zip(model_out_strs, env_out_strs) if m == e) / len(sequence)
    checks = []
    for t in range(1, min(prefixes, seq_len) + 1):
        labels = [f"{inv_action[a]}()" for a in sequence[:t]]
        r = run_bin(["simulate", str(path), "--actions", ";".join(labels), "--steps", str(t), "--json"])
        ok = r["returncode"] == 0
        parsed = None
        if ok:
            try:
                parsed = json.loads(r["stdout"])
            except Exception:
                ok = False
        match_q = match_obs = None
        if parsed:
            fs = parsed.get("final_state", {})
            match_q = fs.get("q") == model_states[t]
            match_obs = fs.get("obs") == model_obs[t]
        checks.append({"prefix": t, "ok": ok, "match_state": match_q, "match_obs": match_obs,
                       "error": (r["stderr"][-200:] if not ok else None)})
    return {
        "compiled": True,
        "spec_path": str(path.relative_to(ROOT)),
        "spec_bytes": path.stat().st_size,
        "original_model_json_bytes": len(json.dumps(model_to_dict(model), sort_keys=True, separators=(",", ":"))),
        "model_stats": model_stats(model),
        "serialized_bytes_per_transition": path.stat().st_size / sum(len(s.transitions) for s in model.states),
        "prefix_checks": checks,
        "all_prefix_checks_passed": all(c["ok"] and c["match_state"] and c["match_obs"] for c in checks),
        "model_vs_independent_env_output_accuracy_on_sequence": model_vs_env_outputs,
        "compile_stdout": comp["stdout"].strip(),
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    cases = [
        ("sm_hidden_after_three", HiddenAfterThreeEnv("l_hidden", seed=20261214, threshold=3)),
        ("sm_toggle_counter", ToggleCounterEnv("l_toggle", "state_machines", seed=20261214)),
        ("fs_v1_cap3", ParamFSEnv("l_fs", n_files=1, max_write=2, capacity=3, seed=20261214)),
        ("res_v1_cap2", ParamResourceEnv("l_res", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=20261214)),
    ]
    if (A_MODELS / "dist_v2_delay1.json").exists():
        from environments.suite import ParamQueueEnv
        cases.append(("dist_v2_delay1", ParamQueueEnv("l_dist", delay=1, queue_cap=3, done_mod=4, seed=20261214)))
    rows = []
    t0 = time.perf_counter()
    for name, env in cases:
        model = load(name)
        spec, meta, idx, out_id = translate_mealy(model, name)
        res = verify(spec, meta, model, env, idx, out_id, prefixes=8 if len(model.states) <= 30 else 4)
        res["source_model"] = name
        rows.append(res)
        print(f"{name:24s} bytes={res['spec_bytes']} compiled={res['compiled']} passed={res.get('all_prefix_checks_passed')} "
              f"bytes/trans={res.get('serialized_bytes_per_transition')}", flush=True)
    out = {
        "binary": str(BIN),
        "binary_commit": "1da5337 (prebuilt release binary in existing evaluation worktree; production core untouched)",
        "wall_s": time.perf_counter() - t0,
        "rows": rows,
        "conclusion": "Translation is feasible but expands each action into a nested-if lookup over all hypothesis states; it does not recover compact causal rules.",
    }
    (RESULTS / "test_l_compatibility.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({r["source_model"]: {k: r.get(k) for k in ("compiled", "all_prefix_checks_passed", "spec_bytes")} for r in rows}, indent=2))


if __name__ == "__main__":
    main()
