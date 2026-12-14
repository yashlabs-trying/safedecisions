"""Test C - causal rule discovery, counterfactual interventions and ambiguity.

Deterministic parts enumerate competing causal hypotheses consistent with training
observations and compute minimal distinguishing observations. Optional LLM part
(WC_RUN_LLM=1) runs genuine local-LLM WorldCoder synthesis on one world per category
and evaluates counterfactual interventions outside the observed history.
"""
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.causal_worlds import (CATEGORIES, CausalWorld, make_causal_worlds,
                                        flow, counterfactual_actions)
from harness.bridge import GenericAction, GenericState, generic_api
from harness.common import save, save_trace, pct, wilson
from harness.planted_models import CORRECT
from harness.sandbox import predict_queries_generic

# Training action subsets chosen to leave competing explanations consistent with the
# observed evidence for each category (realistic limited exploration).
TRAIN_ACTIONS = {
    "conditional_effect": ["set_gate1", "toggle_x", "toggle_x", "set_gate1", "toggle_x"],
    "hidden_precondition": ["pickup", "toggle", "pickup", "toggle"],
    "delayed_consequence": ["press", "tick", "press", "tick"],
    "counter_threshold": ["inc", "inc", "reset", "inc", "inc"],
    "interacting_sequence": ["a", "reset", "a", "reset", "a"],
    "hidden_common_cause": ["cause_on", "cause_off", "cause_on", "cause_off", "cause_on"],
    "identical_observations_hidden_state": ["flip_secret", "flip_secret", "flip_secret"],
    "unseen_mechanism_combination": ["set_gate1", "press", "tick", "inc", "inc", "set_gate0"],
}

REWARD_KIND = {
    "conditional_effect": lambda o: float(o["x"]),
    "hidden_precondition": lambda o: float(o["x"]),
    "delayed_consequence": lambda o: float(o["x"]),
    "counter_threshold": lambda o: float(o["alarm"]),
    "interacting_sequence": lambda o: float(o["x"]),
    "hidden_common_cause": lambda o: float(o["a"] + o["b"]),
    "identical_observations_hidden_state": lambda o: float(o["x"]),
    "unseen_mechanism_combination": lambda o: float(o["alarm"] + o["x"]),
}


def run_candidate(cand, category, actions, initial):
    cand.reset()
    obs = dict(initial)
    rows = []
    for a in actions:
        nxt = cand.step(dict(obs), a)
        rows.append({"state": obs, "action": a, "next_state": nxt, "reward": REWARD_KIND[category](nxt), "done": False})
        obs = nxt
    return rows


class ConditionalTrue:
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "set_gate0": s["gate"] = 0
        elif a == "set_gate1": s["gate"] = 1
        elif a == "toggle_x" and s["gate"] == 1: s["x"] = 1 - s["x"]
        return s
class ConditionalAlways:
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "set_gate0": s["gate"] = 0
        elif a == "set_gate1": s["gate"] = 1
        elif a == "toggle_x": s["x"] = 1 - s["x"]
        return s
class KeyTrue:
    def reset(self): self.key = 0
    def step(self, s, a):
        s = dict(s)
        if a == "pickup": self.key = 1
        elif a == "drop": self.key = 0
        elif a == "toggle" and getattr(self, "key", 0) == 1: s["x"] = 1 - s["x"]
        return s
class AlwaysToggle:
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "toggle": s["x"] = 1 - s["x"]
        return s
class DelayedCandidate:
    def __init__(self, d): self.d = d
    def reset(self): self.pending = 0
    def step(self, s, a):
        s = dict(s)
        if a == "press":
            s["presses"] += 1
            if self.d == 0: s["x"] = 1 - s["x"]
            else: self.pending = self.d
        elif a == "tick":
            s["ticks"] += 1
            if getattr(self, "pending", 0) > 0:
                self.pending -= 1
                if self.pending == 0: s["x"] = 1 - s["x"]
        return s
class ThresholdCandidate:
    def __init__(self, thr): self.thr = thr
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "inc": s["n"] += 1
        elif a == "reset": s["n"] = 0
        s["alarm"] = 1 if s["n"] >= self.thr else 0
        return s
class InteractingCandidate:
    def __init__(self, mode): self.mode = mode
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "reset":
            s["x"] = 0; s["last"] = -1
        elif a == "a":
            if self.mode == "true" and s["last"] == 1: s["x"] = 1
            if self.mode == "reverse" and s["last"] == 1: s["x"] = 0
            if self.mode == "always_a": s["x"] = 1
            s["last"] = 0
        elif a == "b":
            if self.mode == "true" and s["last"] == 0: s["x"] = 0
            if self.mode == "reverse" and s["last"] == 0: s["x"] = 1
            if self.mode == "always_b": s["x"] = 1
            s["last"] = 1
        return s
class CommonCauseCandidate:
    def __init__(self, mode): self.mode = mode
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "cause_on":
            s["a"] = 1; s["b"] = 1
        elif a == "cause_off":
            s["a"] = 0; s["b"] = 0
        elif a == "set_a0":
            s["a"] = 0
            if self.mode == "a_to_b": s["b"] = 0
        elif a == "set_a1":
            s["a"] = 1
            if self.mode == "a_to_b": s["b"] = 1
        elif a == "set_b0":
            s["b"] = 0
            if self.mode == "b_to_a": s["a"] = 0
        elif a == "set_b1":
            s["b"] = 1
            if self.mode == "b_to_a": s["a"] = 1
        return s
class IdenticalObsCandidate:
    def __init__(self, kind): self.kind = kind
    def reset(self): pass
    def step(self, s, a):
        s = dict(s)
        if a == "act":
            if self.kind == "x1": s["x"] = 1
            elif self.kind == "x0": s["x"] = 0
            else: s["x"] = 1 - s["x"]
        return s
class ComboCandidate:
    def __init__(self, gate_req, delay, thr):
        self.gate_req, self.delay, self.thr = gate_req, delay, thr
    def reset(self): self.gate = 0; self.pending = 0
    def step(self, s, a):
        s = dict(s)
        gate = getattr(self, "gate", 0)
        pending = getattr(self, "pending", 0)
        if a == "set_gate1": self.gate = 1
        elif a == "set_gate0": self.gate = 0
        elif a == "press":
            if gate == 1 or not self.gate_req: self.pending = self.delay
        elif a == "tick":
            if getattr(self, "pending", 0) > 0:
                self.pending -= 1
                if self.pending == 0: s["x"] = 1 - s["x"]
        elif a == "inc": s["n"] += 1
        elif a == "reset_n": s["n"] = 0
        s["alarm"] = 1 if (s["n"] >= self.thr and s["x"] == 1) else 0
        return s


def candidates_for(category, env):
    if category == "conditional_effect":
        return {"conditional_gate": ConditionalTrue(), "always_toggle": ConditionalAlways()}
    if category == "hidden_precondition":
        return {"hidden_key_precondition": KeyTrue(), "always_toggle": AlwaysToggle()}
    if category == "delayed_consequence":
        return {f"delay_{d}": DelayedCandidate(d) for d in range(0, 6)}
    if category == "counter_threshold":
        return {f"threshold_{t}": ThresholdCandidate(t) for t in range(1, 8)}
    if category == "interacting_sequence":
        return {"true_order": InteractingCandidate("true"), "reverse_order": InteractingCandidate("reverse"),
                "always_a": InteractingCandidate("always_a"), "always_b": InteractingCandidate("always_b")}
    if category == "hidden_common_cause":
        return {"common_cause": CommonCauseCandidate("common"), "a_causes_b": CommonCauseCandidate("a_to_b"),
                "b_causes_a": CommonCauseCandidate("b_to_a")}
    if category == "identical_observations_hidden_state":
        return {"act_sets_1": IdenticalObsCandidate("x1"), "act_sets_0": IdenticalObsCandidate("x0"),
                "act_flips": IdenticalObsCandidate("flip")}
    return {f"gate{int(g)}_delay{d}_thr{t}": ComboCandidate(g, d, t)
            for g in (True, False) for d in (1, 2, 3) for t in (2, 3, 4)}


def truth_rows(env, actions):
    return flow(env, actions)


def consistent_candidates(category, env, rows, initial):
    out = {}
    for name, cand in candidates_for(category, env).items():
        seq = run_candidate(cand, category, [r["action"] for r in rows], initial)
        ok = all(s["next_state"] == r["next_state"] and abs(s["reward"] - r["reward"]) <= 1e-6 for s, r in zip(seq, rows))
        out[name] = ok
    return out


def minimal_distinguishing(env, category, candidate_names):
    """Minimal action sequence length whose observable outcome differs among competing candidates."""
    cands = {k: v for k, v in candidates_for(category, env).items() if k in candidate_names}
    if len(cands) < 2:
        return None
    init = env.initial
    actions = env.actions
    # BFS over action sequences up to length 4; track candidate simulated trajectories
    from collections import deque
    queue = deque([([], {k: [] for k in cands})])
    for length in range(1, 5):
        nxt_queue = deque()
        for seq, traces in queue:
            for a in actions:
                new_traces = {}
                outcomes = set()
                for k, c in cands.items():
                    # replay candidate from reset over seq+[a]
                    c.reset()
                    obs = dict(init)
                    for past in seq + [a]:
                        obs = c.step(dict(obs), past)
                    new_traces[k] = traces[k] + [obs]
                    outcomes.add(json.dumps(obs, sort_keys=True) + "|" + str(REWARD_KIND[category](obs)))
                if len(outcomes) > 1:
                    return {"length": len(seq) + 1, "sequence": seq + [a]}
                if len(seq) + 1 < 4:
                    nxt_queue.append((seq + [a], new_traces))
        queue = nxt_queue
        if not queue:
            break
    return None


def collect_training(env, actions):
    rows = truth_rows(env, actions)
    exps, trace = [], []
    obs = env.initial
    for r in rows:
        st = GenericState(r["state"], env.family, env.actions, env.mission)
        ns = GenericState(r["next_state"], env.family, env.actions, env.mission)
        exps.append({"state": st, "mission": env.mission, "action": GenericAction(r["action"], env.family),
                     "state_next": ns, "reward": float(r["reward"]), "done": bool(r["done"])})
        obs = r["next_state"]
    return rows, exps


def main():
    t0 = time.time()
    worlds = make_causal_worlds()
    by_cat = {c: [w for w in worlds if w.category == c] for c in CATEGORIES}
    det = {"categories": {}, "worlds": len(worlds)}
    for cat in CATEGORIES:
        w = by_cat[cat][0]
        train_actions = TRAIN_ACTIONS[cat]
        rows = truth_rows(w, train_actions)
        cons = consistent_candidates(cat, w, rows, w.initial)
        consistent_names = [k for k, v in cons.items() if v]
        min_dist = minimal_distinguishing(w, cat, consistent_names)
        # counterfactual interventions not in training
        cf = counterfactual_actions(w, n=40, seed=1234)
        cand_preds = {}
        for name in consistent_names:
            cand = candidates_for(cat, w)[name]
            cand_preds[name] = []
            try:
                cand.reset()
            except Exception:
                pass
            for q in cf:
                try:
                    pred = cand.step(dict(q["state"]), q["action"])
                    cand_preds[name].append({"state": pred, "reward": REWARD_KIND[cat](pred), "done": False})
                except Exception:
                    cand_preds[name].append({"state": None, "reward": None, "done": False})
        accs = {}
        for name, preds in cand_preds.items():
            ok = sum(1 for p, q in zip(preds, cf) if p["state"] is not None and p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6)
            accs[name] = pct(ok, len(cf))
        # ambiguity across variants for identical observability
        variant_note = None
        if cat == "identical_observations_hidden_state":
            w1 = by_cat[cat][1]
            r0 = truth_rows(w, ["flip_secret", "act"])
            r1 = truth_rows(w1, ["flip_secret", "act"])
            variant_note = {"variant0_rows": r0, "variant1_rows": r1,
                            "identical_initial_observations": w.initial == w1.initial,
                            "different_act_outcomes": r0[-1]["next_state"] != r1[-1]["next_state"]}
        det["categories"][cat] = {
            "world": w.family, "train_actions": train_actions,
            "training_observations": len(rows),
            "candidates_tested": len(cons), "consistent_candidates": consistent_names,
            "consistent_count": len(consistent_names),
            "ambiguity_present_after_training": len(consistent_names) > 1,
            "minimal_distinguishing_sequence": min_dist,
            "candidate_counterfactual_accuracy_pct": accs,
            "counterfactual_queries": len(cf),
            "identical_observations_note": variant_note,
        }
        print(f"[C-det] {cat:36s} consistent={len(consistent_names)}/{len(cons)} min_dist={min_dist['length'] if min_dist else None} cf_accs={ {k: round(v,1) for k,v in accs.items()} }", flush=True)

    # Observations required to eliminate threshold hypotheses (random vs boundary-targeted)
    w = by_cat["counter_threshold"][0]
    curves = {"random": [], "targeted_inc": []}
    for budget in [0, 1, 2, 3, 4, 5, 6, 8, 10, 15]:
        rng = random.Random(99)
        acts = [rng.choice(["inc", "reset"]) for _ in range(budget)]
        rows = truth_rows(w, acts)
        cons = consistent_candidates("counter_threshold", w, rows, w.initial)
        curves["random"].append({"budget": budget, "consistent": sum(1 for v in cons.values() if v)})
        rows2 = truth_rows(w, ["inc"] * budget)
        cons2 = consistent_candidates("counter_threshold", w, rows2, w.initial)
        curves["targeted_inc"].append({"budget": budget, "consistent": sum(1 for v in cons2.values() if v)})
    det["threshold_elimination_curves"] = curves

    out = {"deterministic": det, "wall_seconds": time.time() - t0}

    if os.environ.get("WC_RUN_LLM") == "1":
        from harness.wc_runner import run_synthesis
        llm_res = {"runs": [], "categories": {}}
        for cat in CATEGORIES:
            w = by_cat[cat][0]
            train_actions = TRAIN_ACTIONS[cat]
            rows, exps = collect_training(w, train_actions)
            rid = f"causal_{cat}_black"
            res = run_synthesis(w, exps, condition="black_box", model_name="qwen2.5-coder:1.5b",
                                max_step_num=1, max_llm_calls=3, budget_sec=45, seed=0, run_id=rid)
            rec = {"category": cat, "world": w.family, "n_experiences": len(exps),
                   "ok": res.get("ok"), "error": res.get("error"),
                   "train_fit_success": res.get("success_flag"),
                   "transit_success_ratio": res.get("transit_success_ratio"),
                   "reward_success_ratio": res.get("reward_success_ratio"),
                   "guard": res.get("guard"), "elapsed_sec": res.get("elapsed_sec")}
            if res.get("ok"):
                cf = counterfactual_actions(w, n=30, seed=555)
                queries = [[q["state"], q["action"]] for q in cf]
                pred = predict_queries_generic(w.family, w.schema, w.types, w.actions,
                                               res["transit_code"], res["reward_code"], w.mission, queries, timeout=30)
                preds = pred.get("predictions") or []
                emitted = wrong = err = correct = 0
                for q, p in zip(cf, preds):
                    if p.get("ok"):
                        emitted += 1
                        if p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6 and bool(p["done"]) == bool(q["done"]):
                            correct += 1
                        else:
                            wrong += 1
                    else:
                        err += 1
                rec["counterfactual"] = {"requested": len(cf), "emitted": emitted, "correct": correct,
                                         "wrong": wrong, "error": err,
                                         "accuracy_pct": pct(correct, emitted),
                                         "coverage_pct": pct(emitted, len(cf))}
                rec["transit_code"] = res["transit_code"]
                rec["reward_code"] = res["reward_code"]
                rec["ambiguity_represented"] = False
                rec["ambiguity_note"] = "WorldModel returns one transit/reward program; no uncertainty/competing-hypothesis channel exists in source or API."
                # scan LLM response text for ambiguity recognition language
                try:
                    trace_lines = Path(res["guard"]["trace_path"]).read_text().splitlines()
                    texts = " ".join(json.loads(l).get("response", "") or "" for l in trace_lines if l.strip())
                    rec["llm_response_mentions_ambiguity_words"] = any(wd in texts.lower() for wd in ["ambiguous", "multiple possible", "cannot determine", "not enough information", "uncertain"])
                except Exception:
                    pass
            llm_res["runs"].append(rec)
            llm_res["categories"][cat] = {k: v for k, v in rec.items() if k not in ("transit_code", "reward_code")}
            print(f"[C-LLM] {cat:36s} ok={rec['ok']} train_fit={rec.get('train_fit_success')} cf={rec.get('counterfactual')}", flush=True)
        save("test_c_llm.json", llm_res)
        out["llm"] = {k: v for k, v in llm_res.items() if k != "runs"}
    save("test_c_causal.json", out)
    print(json.dumps({c: {"consistent": v["consistent_count"], "min_dist": v["minimal_distinguishing_sequence"], "cf": v["candidate_counterfactual_accuracy_pct"]} for c, v in det["categories"].items()}, indent=1))


if __name__ == "__main__":
    main()
