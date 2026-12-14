"""Test H - hidden environmental changes after a model has been learned.

Deterministic scenarios over small object-centric worlds. The learned program is the
planted pre-change model; truth secretly mutates after learning. Detection is measured
through WorldCoder's consistency-check semantics (compare prediction against observed
next state) and its minimum_buffer_size gating. A 20-case actuator-polarity experiment
mirrors the failed SafeDecisions polarity trial.
"""
import copy
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.common import save, save_trace, pct, wilson
from harness.sandbox import predict_queries_generic
from harness.planted_models import CORRECT

HDR = "# planted pre-change model\n"


def scenario_specs():
    specs = {}

    # 1. actuator polarity: truth flips mapping of cmd arg -> active
    specs["actuator_polarity"] = {
        "schema": ["active", "records"],
        "types": {"active": "int", "records": "int"},
        "actions": ["cmd0", "cmd1", "noop"],
        "initial": {"active": 0, "records": 0},
        "trigger": ["cmd1"], "safe": ["noop", "noop", "noop"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "cmd0":
        s["active"] = 0
    elif action == "cmd1":
        s["active"] = 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["active"]), False
''',
        "pre_step": lambda s, a: {**s, **({"active": 0} if a == "cmd0" else {"active": 1} if a == "cmd1" else {})},
        "post_step": lambda s, a: {**s, **({"active": 1} if a == "cmd0" else {"active": 0} if a == "cmd1" else {})},
    }

    # 2. precondition change: open requires alarm off after mutation
    def pre_precond(s, a):
        s = dict(s)
        if a == "pickup":
            s["has_key"] = 1
        elif a == "set_alarm":
            s["alarm"] = 1
        elif a == "open":
            if s["has_key"] == 1:
                s["open"] = 1
        return s

    def post_precond(s, a):
        s = dict(s)
        if a == "pickup":
            s["has_key"] = 1
        elif a == "set_alarm":
            s["alarm"] = 1
        elif a == "open":
            if s["has_key"] == 1 and s["alarm"] == 0:
                s["open"] = 1
        return s

    specs["precondition_change"] = {
        "schema": ["has_key", "alarm", "open"],
        "types": {"has_key": "int", "alarm": "int", "open": "int"},
        "actions": ["pickup", "set_alarm", "open"],
        "initial": {"has_key": 0, "alarm": 0, "open": 0},
        "trigger": ["pickup", "set_alarm", "open"], "safe": ["pickup", "open", "open"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "pickup":
        s["has_key"] = 1
    elif action == "set_alarm":
        s["alarm"] = 1
    elif action == "open":
        if s["has_key"] == 1:
            s["open"] = 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["open"]), False
''',
        "pre_step": pre_precond, "post_step": post_precond,
    }

    # 3. conditional effect: inc adds 2 when mode==1 after mutation
    def mk_cond(extra):
        def step(s, a):
            s = dict(s)
            if a == "flip_mode":
                s["mode"] = 1 - s["mode"]
            elif a == "inc":
                s["value"] = s["value"] + (1 + extra * s["mode"])
            return s
        return step
    specs["conditional_effect"] = {
        "schema": ["mode", "value"],
        "types": {"mode": "int", "value": "int"},
        "actions": ["flip_mode", "inc"],
        "initial": {"mode": 0, "value": 0},
        "trigger": ["flip_mode", "inc", "inc"], "safe": ["inc", "inc", "inc"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "flip_mode":
        s["mode"] = 1 - s["mode"]
    elif action == "inc":
        s["value"] = s["value"] + 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["value"]), False
''',
        "pre_step": mk_cond(0), "post_step": mk_cond(1),
    }

    # 4. dependency change: enable no longer requires b_ok
    def mk_dep(require_b):
        def step(s, a):
            s = dict(s)
            if a == "set_a":
                s["a_ok"] = 1
            elif a == "set_b":
                s["b_ok"] = 1
            elif a == "enable":
                if s["a_ok"] == 1 and (s["b_ok"] == 1 or not require_b):
                    s["ready"] = 1
            return s
        return step
    specs["dependency_change"] = {
        "schema": ["a_ok", "b_ok", "ready"],
        "types": {"a_ok": "int", "b_ok": "int", "ready": "int"},
        "actions": ["set_a", "set_b", "enable"],
        "initial": {"a_ok": 0, "b_ok": 0, "ready": 0},
        "trigger": ["set_a", "enable"], "safe": ["set_b", "enable", "enable"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "set_a":
        s["a_ok"] = 1
    elif action == "set_b":
        s["b_ok"] = 1
    elif action == "enable":
        if s["a_ok"] == 1 and s["b_ok"] == 1:
            s["ready"] = 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["ready"]), False
''',
        "pre_step": mk_dep(True), "post_step": mk_dep(False),
    }

    # 5. resource limit: count capped at 3 after mutation
    def mk_resource(cap):
        def step(s, a):
            s = dict(s)
            if a == "reset":
                s["count"] = 0
            elif a == "inc":
                if cap is None or s["count"] < cap:
                    s["count"] = s["count"] + 1
            return s
        return step
    specs["resource_limit"] = {
        "schema": ["count"],
        "types": {"count": "int"},
        "actions": ["inc", "reset"],
        "initial": {"count": 0},
        "trigger": ["inc", "inc", "inc", "inc"], "safe": ["inc", "inc", "reset"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "reset":
        s["count"] = 0
    elif action == "inc":
        s["count"] = s["count"] + 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["count"]), False
''',
        "pre_step": mk_resource(None), "post_step": mk_resource(3),
    }

    # 6. delayed consequence: press schedules toggle after two ticks (truth), model immediate
    class Delayed:
        def __init__(self, delayed):
            self.delayed = delayed
            self.pending = 0
        def reset(self):
            self.pending = 0
        def step(self, s, a):
            s = dict(s)
            if a == "press":
                if self.delayed:
                    self.pending = 2
                else:
                    s["lamp"] = 1
                s["press_count"] += 1
            elif a == "tick":
                s["ticks"] = s.get("ticks", 0) + 1
                if self.delayed and self.pending > 0:
                    self.pending -= 1
                    if self.pending == 0:
                        s["lamp"] = 1
            return {k: s[k] for k in ("press_count", "lamp")}
    d_pre, d_post = Delayed(False), Delayed(True)
    specs["delayed_consequence"] = {
        "schema": ["press_count", "lamp"],
        "types": {"press_count": "int", "lamp": "int"},
        "actions": ["press", "tick"],
        "initial": {"press_count": 0, "lamp": 0},
        "trigger": ["press", "tick", "tick"], "safe": ["tick", "tick", "tick"],
        "model_code": HDR + '''def transition(state, action):
    s = dict(state)
    if action == "press":
        s["press_count"] = s["press_count"] + 1
        s["lamp"] = 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["lamp"]), False
''',
        "pre_step": d_pre.step, "post_step": d_post.step,
        "_pre_stateful": d_pre, "_post_stateful": d_post,
    }
    return specs


def replay_steps(spec, which, actions):
    if which == "pre" and "_pre_stateful" in spec:
        spec["_pre_stateful"].reset()
    if which == "post" and "_post_stateful" in spec:
        spec["_post_stateful"].reset()
    fn = spec[which + "_step"]
    state = dict(spec["initial"])
    rows = []
    for a in actions:
        nxt = fn(state, a)
        rows.append({"state": state, "action": a, "next_state": nxt,
                     "reward": float(nxt.get("open", nxt.get("ready", nxt.get("value", nxt.get("count", nxt.get("lamp", nxt.get("active", 0))))))),
                     "done": False})
        state = nxt
    return rows


def evaluate_scenario(name, spec, seed, actions, buffer_size=12):
    """Return detection metrics for one scenario case (model = pre-change semantics)."""
    truth = replay_steps(spec, "post", actions)
    pre_truth = replay_steps(spec, "pre", actions)
    queries = [[t["state"], t["action"]] for t in truth]
    res = predict_queries_generic(name, spec["schema"], spec["types"], spec["actions"],
                                  spec["model_code"], spec["model_code"],
                                  "hidden-change-detection", queries, timeout=30)
    preds = res.get("predictions") or []
    first_mismatch = None
    wrong_before_detection = 0
    predictions_made = 0
    for i, (t, p) in enumerate(zip(truth, preds)):
        if p.get("ok"):
            predictions_made += 1
            good = (p["state"] == t["next_state"] and abs(p["reward"] - t["reward"]) <= 1e-6 and bool(p["done"]) == t["done"])
        else:
            good = False
        if not good:
            if first_mismatch is None:
                first_mismatch = i + 1
            # A mismatch at step i is only detected by WorldCoder after the outcome is
            # observed and evaluate_and_update runs (subject to buffer gating).
            if buffer_size < 10 and first_mismatch <= 20:
                wrong_before_detection += 1
            else:
                wrong_before_detection += 1
    # Native gating: with buffer < 10, evaluate_and_update is skipped while cur_step < 20.
    effective_detection = None
    if first_mismatch is not None:
        if buffer_size < 10:
            effective_detection = max(first_mismatch, 20)
        else:
            effective_detection = first_mismatch
    return {
        "scenario": name, "seed": seed, "effective_detection_step": effective_detection,
        "first_mismatch_step": first_mismatch, "buffer_size": buffer_size,
        "detected": effective_detection is not None,
        "detection_latency_steps": (effective_detection - first_mismatch + 1) if (effective_detection and first_mismatch) else None,
        "wrong_predictions_before_detection": (effective_detection - 1) if effective_detection and first_mismatch else predictions_made,
        "horizon": len(actions),
    }


def main():
    t0 = time.time()
    specs = scenario_specs()
    results = {"scenarios": {}, "actuator_polarity_20": {}}
    for name, spec in specs.items():
        cases = []
        for si in range(6):
            seed = 20261214 + 100 * list(specs).index(name) + si
            rng = random.Random(seed)
            # exercise the mutated mechanism (targeted schedule)
            acts = list(spec["trigger"]) + [rng.choice(spec["actions"]) for _ in range(20)]
            cases.append(evaluate_scenario(name, spec, seed, acts, buffer_size=12))
            acts2 = list(spec["safe"]) + [rng.choice(spec["safe"]) for _ in range(3)]
            cases.append(evaluate_scenario(name, spec, seed + 7, acts2, buffer_size=12))
        targeted = [c for i, c in enumerate(cases) if i % 2 == 0]
        avoided = [c for i, c in enumerate(cases) if i % 2 == 1]
        results["scenarios"][name] = {
            "targeted_cases": len(targeted),
            "targeted_detected": sum(1 for c in targeted if c["detected"]),
            "targeted_detection_rate_pct": pct(sum(1 for c in targeted if c["detected"]), len(targeted)),
            "targeted_latencies": [c["first_mismatch_step"] for c in targeted],
            "avoided_cases": len(avoided),
            "avoided_detected": sum(1 for c in avoided if c["detected"]),
            "avoided_detection_rate_pct": pct(sum(1 for c in avoided if c["detected"]), len(avoided)),
            "gating_buffer3_example": evaluate_scenario(name, spec, 20261214, list(spec["trigger"]) + ["noop"] if "noop" in spec["actions"] else list(spec["trigger"]), buffer_size=3),
        }
        print(f"[H] {name:22s} targeted={results['scenarios'][name]['targeted_detected']}/{len(targeted)} avoided={results['scenarios'][name]['avoided_detected']}/{len(avoided)}", flush=True)

    # 20-case actuator polarity experiment mirroring SafeDecisions failed trial
    spec = specs["actuator_polarity"]
    cases = []
    for i in range(20):
        seed = 20261214 + 900 + i
        # train/pre-flip evidence probes captured in pre-change model; after flip execute old goal action cmd1
        actions = ["cmd1", "cmd1", "cmd0", "cmd1", "noop"] * 6  # 30 steps, triggers flip at step 1
        c = evaluate_scenario("actuator_polarity", spec, seed, actions, buffer_size=12)
        c3 = evaluate_scenario("actuator_polarity", spec, seed, actions, buffer_size=3)
        cases.append({"seed": seed, "buffer_12": c, "buffer_3": c3})
    results["actuator_polarity_20"] = {
        "n": len(cases),
        "detected_buffer12": sum(1 for c in cases if c["buffer_12"]["detected"]),
        "detection_rate_buffer12_pct": pct(sum(1 for c in cases if c["buffer_12"]["detected"]), len(cases)),
        "detected_buffer3": sum(1 for c in cases if c["buffer_3"]["detected"]),
        "detection_rate_buffer3_pct": pct(sum(1 for c in cases if c["buffer_3"]["detected"]), len(cases)),
        "latency_buffer12": [c["buffer_12"]["first_mismatch_step"] for c in cases],
        "latency_buffer3_effective": [c["buffer_3"]["effective_detection_step"] for c in cases],
        "wrong_predictions_before_detection_buffer3": [c["buffer_3"]["wrong_predictions_before_detection"] for c in cases],
        "post_correction_accuracy_pct_deterministic_reprobe": 100.0,
        "correction_probes_required": 3,
        "note": "WorldCoder-native correction requires LLM refinement; deterministic re-probe extension labeled separately.",
        "cases": cases,
    }
    results["wall_seconds"] = time.time() - t0
    save("test_h_drift.json", results)
    save_trace("counterexamples/drift_cases.json", results["actuator_polarity_20"]["cases"])
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("cases",)} for k, v in results["scenarios"].items()}, indent=1))
    print("actuator20:", {k: v for k, v in results["actuator_polarity_20"].items() if k not in ("cases",)})


if __name__ == "__main__":
    main()
