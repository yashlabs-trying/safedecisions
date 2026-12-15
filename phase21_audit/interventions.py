"""Controlled diagnostic interventions A-D/F (oracle assistance explicitly labeled)."""
from __future__ import annotations
import json, signal, time
from pathlib import Path
from phase21.worlds import SPECS, get_spec, make_world
from phase21.engine import IncrementalConstructor, construct_phase21
from phase21.hypotheses import generate_hypotheses, LatentHypothesis
from phase21.evaluate import evaluate_strict_open_loop, make_schedule, truth_trajectory

OUT = Path("reports/phase21-root-cause-audit/raw/interventions.json")
SPECS_BY_ID = {s["id"]: s for s in SPECS}
IDX = {s["id"]: i for i, s in enumerate(SPECS)}


class Timeout(Exception): pass
def _h(sig, frame): raise Timeout("diag_timeout")


def deterministic_hidden_specs():
    return [s for s in SPECS if s["category"] not in ("negative_control_observable", "ambiguous_unidentifiable")]


def oracle_hypothesis(env_id):
    spec = get_spec(env_id); world = make_world(env_id)
    labels = world.labels(); L = {role: lab for lab, role in world._role_by_label.items()}
    hidden_init = tuple(spec["initial"][spec["observe_n"]:])
    kind = spec["kind"]; p = spec["params"]
    fam = None; params = None; init = hidden_init
    if kind == "flag_gate_toggle_reset":
        fam = "bool_toggle_reset"; params = {"toggle": L["pulse"], "reset": L["reset"]}
    elif kind == "flag_latch_set_reset":
        fam = "bool_set_reset"; params = {"set_true": L["set_on"], "set_false": L["set_off"]}
    elif kind == "flag_guard_toggle":
        fam = "bool_toggle"; params = {"toggle": L["flip"]}
    elif kind == "flag_mirror_toggle":
        fam = "bool_toggle"; params = {"toggle": L["flip"]}
    elif kind == "counter_inc_reset_bonus":
        fam = "counter_inc_reset"
        params = {"inc": L.get("inc") or L.get("tick"), "reset": L.get("claim") or L.get("collect")}
    elif kind == "counter_cap_bonus":
        fam = "counter_inc_cap_reset"
        params = {"inc": L["push"], "reset": L["fire"], "cap": p["cap"]}
    elif kind == "counter_up_down":
        fam = "counter_up_down_cap"
        params = {"up": L["deposit"], "down": L["withdraw"], "cap": p["cap"]}
    elif kind == "prev_repeat_boost":
        fam = "prev_action_flag"; params = {"trigger": L["tap"]}
    elif kind == "prev_strike_gate":
        fam = "prev_action_flag"; params = {"trigger": L["arm"]}
    elif kind == "prev_pair_effect":
        fam = "prev_action_flag"; params = {"trigger": L["prime"]}
    elif kind == "prev_sequence_gate":
        fam = "prev_action_flag"; params = {"trigger": L["key"]}
    elif kind == "mode_router":
        fam = "mode_cycle"; params = {"cycle": L["rotate"], "mod": p["k"], "reset": L["clear"]}
    elif kind == "mode_gate":
        fam = "mode_cycle"; params = {"cycle": L["turn"], "mod": p["k"], "reset": L["reset"]}
    elif kind == "mode_accumulate":
        fam = "mode_cycle"; params = {"cycle": L["spin"], "mod": p["k"], "reset": L["clear"]}
    elif kind == "mode_four":
        fam = "mode_cycle"; params = {"cycle": L["cycle"], "mod": p["k"], "reset": L["reset"]}
    elif kind == "delay_signal":
        fam = "delay_timer"; params = {"start": L["send"], "tick": L["tick"], "clear": L["clear"], "delay": p["delay"]}
    elif kind == "delay_value":
        start = L.get("arm") or L.get("charge"); tickr = L.get("wait") or L.get("tick")
        clr = L.get("cancel") or L.get("reset")
        fam = "delay_timer"; params = {"start": start, "tick": tickr, "clear": clr, "delay": p["delay"]}
    elif kind == "delay_toggle":
        fam = "delay_timer"; params = {"start": L["start"], "tick": L["tick"], "clear": L["drain"], "delay": p["delay"]}
    elif kind == "mod_gate":
        fam = "mode_cycle"; params = {"cycle": L.get("step") or L.get("advance"), "mod": p["k"], "reset": L["reset"]}
    elif kind == "mod_accum":
        fam = "mode_cycle"; params = {"cycle": L["tick"], "mod": p["k"], "reset": L["reset"]}
    elif kind == "combo_flag_counter":
        fam = "flag_counter"
        params = {"toggle": L.get("pulse") or L.get("flip"),
                  "inc": L.get("work") or L.get("produce"),
                  "reset_counter": L.get("score") or L.get("cash")}
    elif kind == "combo_two_flags_and":
        fam = "two_flags"; params = {"toggle0": L["toggle_a"], "toggle1": L["toggle_b"]}
    elif kind == "combo_two_flags_xor":
        fam = "two_flags"; params = {"toggle0": L["flip0"], "toggle1": L["flip1"]}
    if fam is None:
        return None
    hs = generate_hypotheses(labels)
    for h in hs:
        if h.family == fam and h.params == params and list(h.initial) == list(init):
            return h
    # fallback: match family/params ignoring init, then set init? report if mismatch
    for h in hs:
        if h.family == fam and h.params == params:
            # replace initial consistency not safe; return match anyway only if initial matches
            raise RuntimeError(f"oracle init mismatch {env_id} {fam} {params} want {init} got {h.initial}")
    raise RuntimeError(f"oracle hypothesis not found for {env_id} {fam} {params} init {init}")


class ExposedWorld:
    capabilities = {"inspect": True, "observe": True, "execute": True,
                    "reset": True, "snapshot": True, "restore": True}
    def __init__(self, world):
        self.world = world; self.spec = world.spec
    def initial(self): return self.world.initial()
    def labels(self): return self.world.labels()
    def try_step(self, s, a): return self.world.try_step(s, a)
    def reward(self, s): return self.world.reward(s)
    def terminated(self, s): return self.world.terminated(s)
    def invariants(self, s): return self.world.invariants(s)
    def observe_state(self, s): return tuple(s)  # exposes hidden state (oracle)
    def metadata(self): return {"capabilities": dict(self.capabilities), "n_labels": len(self.labels())}


class OracleConstructor(IncrementalConstructor):
    def __init__(self, world, config, env_id, budget, seed, oracle, decoys=0):
        super().__init__(world, config, env_id, budget, seed)
        self._oracle = oracle; self._decoys = decoys
    def _generate_hypotheses(self):
        if self.all_hypotheses is None:
            base = generate_hypotheses(self.labels)
            if self._decoys > 0:
                others = [h for h in base if h.name != self._oracle.name][:self._decoys]
                self.all_hypotheses = [self._oracle] + others
            else:
                self.all_hypotheses = [self._oracle]
        return super()._generate_hypotheses()


def eval_model_result(res, env_id, n_obs=None, exposed=False):
    idx = IDX[env_id]
    world = ExposedWorld(make_world(env_id)) if exposed else make_world(env_id)
    sched = make_schedule(env_id, 1000, 900000 + idx * 131)
    init_obs, rows = truth_trajectory(env_id, sched)
    if exposed:
        # rebuild rows with full-state observation
        w = ExposedWorld(make_world(env_id)); full = w.initial(); rows = []
        init_obs = tuple(full)
        for lab in sched:
            ns, ok = w.try_step(full, lab)
            if ok: full = tuple(ns)
            rows.append({"action": lab, "accepted": bool(ok), "state": list(full),
                         "reward": w.reward(full), "terminated": bool(w.terminated(full)),
                         "invariants": [bool(x) for x in w.invariants(full)]})
        n_obs = len(init_obs)
    if n_obs is None:
        n_obs = get_spec(env_id)["observe_n"]
    return evaluate_strict_open_loop(res.gate, res.model, n_obs, init_obs, rows)


def run_with_timeout(fn, timeout=8.0):
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        return fn()
    except Timeout as e:
        return "TIMEOUT"
    except Exception as e:
        return f"ERROR:{type(e).__name__}:{e}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)


def main():
    specs = deterministic_hidden_specs()
    out = {"A_full_state_exposed": [], "B_oracle_update_candidate": [], "C_oracle_among_decoys": [],
           "D_informative_observations": []}
    # A: expose full state; run E budget500 on exposed world
    for s in specs:
        eid = s["id"]; idx = IDX[eid]
        world = ExposedWorld(make_world(eid))
        def runA():
            return construct_phase21("E", eid, world, 500, seed=2026 + idx * 53)
        res = run_with_timeout(runA, 10.0)
        if isinstance(res, str):
            out["A_full_state_exposed"].append({"id": eid, "error": res})
            print("A", eid, res); continue
        ol = eval_model_result(res, eid, exposed=True)
        rec = {"id": eid, "split": s["split"], "category": s["category"],
               "success80": bool(ol["horizons"]["80"]["complete"]),
               "complete1000": bool(ol["horizons"]["1000"]["complete"]),
               "accuracy": ol["transition_accuracy_pct"], "coverage": ol["coverage_pct"],
               "hallucination": ol["silent_hallucination_pct"], "error": res.error,
               "model_vars": getattr(res.model, "var_names", [])}
        out["A_full_state_exposed"].append(rec)
        print("A", eid, "succ80", rec["success80"], "h1000", rec["complete1000"], "acc", rec["accuracy"])
    # B/C: oracle hypothesis only, and oracle + decoys
    for name, decoys in (("B_oracle_update_candidate", 0), ("C_oracle_among_decoys", 12)):
        for s in specs:
            eid = s["id"]; idx = IDX[eid]
            try:
                oracle = oracle_hypothesis(eid)
            except Exception as exc:
                out[name].append({"id": eid, "error": f"oracle_map_error:{exc}"}); continue
            def runX():
                c = OracleConstructor(make_world(eid), "E", eid, 500, 2026 + idx * 53, oracle, decoys=decoys)
                return c.run()
            res = run_with_timeout(runX, 10.0)
            if isinstance(res, str):
                out[name].append({"id": eid, "oracle": oracle.name, "error": res})
                print(name[:1], eid, res); continue
            ol = eval_model_result(res, eid)
            rec = {"id": eid, "split": s["split"], "category": s["category"], "oracle": oracle.name,
                   "validated": res.metrics["validated_latent_discovery"],
                   "success80": bool(ol["horizons"]["80"]["complete"]),
                   "complete1000": bool(ol["horizons"]["1000"]["complete"]),
                   "accuracy": ol["transition_accuracy_pct"], "coverage": ol["coverage_pct"],
                   "hallucination": ol["silent_hallucination_pct"], "error": res.error,
                   "first_validated_action": res.metrics.get("first_validated_action"),
                   "hypothesis_attempts": res.metrics.get("hypothesis_attempts"),
                   "targeted_experiments": res.metrics.get("targeted_experiments")}
            out[name].append(rec)
            print(name[:1], eid, "sel", res.metrics.get("discovered_hypothesis"), "val", rec["validated"],
                  "succ80", rec["success80"], "h1000", rec["complete1000"], "err", res.error)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print("written", OUT)

if __name__ == "__main__":
    main()
