"""Separate ORACLE diagnostics for failed sealed environments.

Oracle results are never mixed into normal benchmark scores. Interventions:
- additional real-action budget (100 -> 500)
- full-state observation oracle (reveals hidden state count/type/initial/dependencies)
- full-state + mathematical synthesis (grammar/structure availability)
- correct role-guided experiment sequence oracle (oracle experiment schedule)
- correct reusable adapter injection into persistent memory (supported kinds only)
- exact reference mechanism ceiling (white-box by definition; not a learner result)
"""
from __future__ import annotations
import copy, json, os, signal, time
from pathlib import Path
from phase24 import sealed_worlds24 as Q
from phase24.memory import PersistentMechanismMemory
import phase24.run_phase24 as R
from phase24.engine24 import Phase24Constructor
import phase24.engine24 as E24
import phase23.engine23 as E23
import phase21.engine as E21
from phase22.fast_fit import fit_latent_candidate_fast
from phase24.synthesis24 import fit_latent_candidate24


class OracleSequenceConstructor(Phase24Constructor):
    def __init__(self, world, cfg, env_id, budget, seed=2026, memory=None, role_order=None):
        super().__init__(world, cfg, env_id, budget, seed, memory=memory)
        self._oracle_role_order = list(role_order or [])
        self._oracle_sched = []
        self._oracle_pos = 0

    def _build_oracle_schedule(self):
        labs = list(self.labels)
        # map oracle roles to labels via provided role list order
        ordered = []
        if self._oracle_role_order:
            for role in self._oracle_role_order:
                for lab in labs:
                    if lab not in ordered:
                        ordered.append(lab)
        if len(ordered) < len(labs):
            ordered += [x for x in labs if x not in ordered]
        seq = []
        # cover each action invididually and in repeated blocks, then role-ordered cycles
        for k in (1, 2, 3, 4, 5):
            for lab in ordered:
                seq.extend([lab] * k)
        for a in ordered:
            for b in ordered:
                if a != b:
                    seq.extend([a, b, a, b, b, a])
        return seq

    def _next_exploration_action(self):
        if not self._oracle_sched:
            self._oracle_sched = self._build_oracle_schedule()
        if self._oracle_pos >= len(self._oracle_sched):
            # repeat with extra blocks if budget remains
            self._oracle_sched = self._build_oracle_schedule()
            self._oracle_pos = 0
        lab = self._oracle_sched[self._oracle_pos]
        self._oracle_pos += 1
        self._last_explore_action = lab
        return lab


def _oracle_construct_with_seq(spec, cfg, budget, seed, idx, timeout=3.0):
    role_order = list(spec["roles"])
    world = Q.make_world(spec["id"])
    old21 = E21.fit_latent_candidate; old23 = E23.fit_latent_candidate_fast
    try:
        fitfn = fit_latent_candidate24 if cfg in ("C", "E", "F", "G", "H", "I") else fit_latent_candidate_fast
        E21.fit_latent_candidate = fitfn; E23.fit_latent_candidate_fast = fitfn
        ctor = OracleSequenceConstructor(world, cfg, spec["id"], budget, seed=seed, role_order=role_order)
        return ctor.run()
    finally:
        E21.fit_latent_candidate = old21; E23.fit_latent_candidate_fast = old23


def _summary_from_run(r, label, intervention):
    return {"label": label, "intervention": intervention, "genuine_hidden_discovery": r["genuine_hidden_discovery"],
            "strict1000": r["strict1000_genuine"], "complete80": r["construction_success"],
            "accuracy_pct": r["open_loop"]["transition_accuracy_pct"],
            "coverage_pct": r["open_loop"]["coverage_pct"],
            "hallucination_pct": r["open_loop"]["silent_hallucination_pct"],
            "false_safe": r["open_loop"]["false_safe_predictions"],
            "actions": r["discovery_actions"], "timed_out": r["timed_out"],
            "discovered_hypothesis": r["discovered_hypothesis"], "error": r.get("error"),
            "latent_vars": r.get("latent_vars")}


def _run_seq_oracle(spec, cfg, budget, seed, idx, label, intervention, timeout=3.0):
    t0 = time.perf_counter(); timed = False; err = None
    old = signal.signal(signal.SIGALRM, R._h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = _oracle_construct_with_seq(spec, cfg, budget, seed, idx, timeout=timeout)
    except R.Timeout:
        timed = True; err = "timeout"; res = None
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"; res = None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    if res is None:
        return {"label": label, "intervention": intervention, "genuine_hidden_discovery": False,
                "strict1000": False, "complete80": False, "accuracy_pct": 0.0, "coverage_pct": 0.0,
                "hallucination_pct": None, "false_safe": 0, "actions": 0, "timed_out": timed,
                "discovered_hypothesis": None, "error": err, "latent_vars": []}
    world = Q.make_world(spec["id"]); schedule = R._make_schedule(world, 1000, 920000 + idx * 137)
    ol = R._eval_sequence(res.gate, res.model, world, schedule, timeout=0.8)
    m = res.metrics; lat = list(m.get("discovered_latent_vars") or [])
    used = R._values_used_by_latent(getattr(res.model, "to_rule_json", lambda: {})(), lat)
    complete80 = bool(ol.get("horizons", {}).get("80", {}).get("complete"))
    complete1000 = bool(ol.get("horizons", {}).get("1000", {}).get("complete"))
    genuine = bool(spec["hidden_scope"] and m.get("validated_latent_discovery") and lat and used and complete80)
    return {"label": label, "intervention": intervention, "genuine_hidden_discovery": genuine,
            "strict1000": bool(genuine and complete1000), "complete80": complete80,
            "accuracy_pct": ol.get("transition_accuracy_pct"), "coverage_pct": ol.get("coverage_pct"),
            "hallucination_pct": ol.get("silent_hallucination_pct"),
            "false_safe": ol.get("false_safe_predictions", 0), "actions": int(m.get("real_action_executions", 0)),
            "timed_out": timed and (res.error == "timeout" if hasattr(res, "error") else False),
            "discovered_hypothesis": m.get("discovered_hypothesis"), "error": res.error,
            "latent_vars": lat}


def _adapter_mapping(kind, params):
    if kind in ("hidden_countdown", "hidden_delayed_pulse"):
        return "delay_timer", {"delay": int(params.get("delay", 2))}
    if kind == "hidden_counter_gate":
        return "counter_inc_cap_reset", {"cap": int(params.get("threshold", 3))}
    if kind == "hidden_counter_bonus":
        return "counter_inc_two_resets", {}
    if kind == "hidden_flag_counter":
        return "flag_counter", {}
    if kind == "hidden_mod":
        return "mode_cycle", {"mod": int(params.get("mod", 3))}
    if kind == "hidden_rare_threshold" and int(params.get("threshold", 5)) <= 4:
        return "counter_inc_cap_reset", {"cap": int(params.get("threshold", 4))}
    return None, None


def main():
    sample = ["p24_hidden_counter_bonus_v0_dev", "p24_hidden_countdown_v0_dev",
              "p24_hidden_delayed_pulse_v0_dev", "p24_hidden_counter_gate_v0_dev",
              "p24_hidden_flag_counter_v0_dev", "p24_hidden_mod_v0_dev",
              "p24_hidden_coupled_counters_v0_dev", "p24_hidden_permissions_v0_dev",
              "p24_hidden_fsm_v0_dev", "p24_hidden_composed_cf_v0_dev"]
    spec_map = {s["id"]: s for s in Q.SPECS}
    out = {"schema": "phase24_oracle_diagnostics_v1",
           "note": "Oracle interventions are separate from normal benchmark results.",
           "cases": []}
    t0 = time.perf_counter()
    for idx, eid in enumerate(sample):
        spec = spec_map[eid]
        # base: reuse the frozen normal b100 E result if available
        base_raw = json.load(open("reports/phase24-mathematical-discovery/raw/sealed24_b100.json"))
        b = next((r for r in base_raw["records"] if r["id"] == eid and r["config"] == "E" and r["budget"] == 100), None)
        base = _summary_from_run(b, "base", "none") if b else None
        entries = {"base": base}
        # additional budget
        r = R.run_one(spec, "E", 500, 2026, idx, timeout=3.0)
        entries["additional_budget_500"] = _summary_from_run(r, "additional_budget_500", "additional observation budget 5x")
        # full-state observation oracle: config E (learned rules over exposed full state)
        r = R.run_one(spec, "E", 100, 2026, idx, timeout=3.0, oracle_full_state=True)
        entries["full_state_oracle_E"] = _summary_from_run(r, "full_state_oracle_E", "full-state observation oracle (hidden count/type/initial/dependencies exposed)")
        # full-state + synthesis config C
        r = R.run_one(spec, "C", 100, 2026, idx, timeout=3.0, oracle_full_state=True)
        entries["full_state_oracle_C"] = _summary_from_run(r, "full_state_oracle_C", "full-state oracle + synthesis grammar/structure")
        # role-guided oracle experiment selectors, configs C and E
        entries["oracle_experiment_C"] = _run_seq_oracle(spec, "C", 100, 2026, idx, "oracle_experiment_C", "correct role-guided experiment sequence")
        entries["oracle_experiment_E"] = _run_seq_oracle(spec, "E", 100, 2026, idx, "oracle_experiment_E", "correct role-guided experiment sequence")
        # oracle reusable adapter injection for supported kinds
        fam, nparams = _adapter_mapping(spec["kind"], spec["params"])
        if fam is not None:
            path = f"/tmp/p24_oracle_adapter_{idx}.json"
            if os.path.exists(path): os.remove(path)
            mem = PersistentMechanismMemory(path, run_id=f"oracle-adapter-{idx}")
            schema = R.Q.make_world(eid).spec
            schema = {"n_obs": spec["observe_n"], "n_actions": len(spec["roles"]),
                      "obs_types": ["int"] * spec["observe_n"]}
            p = mem.write_pattern(fam, nparams, schema, "oracle-seed", source="oracle_reusable_adapter")
            mem.record_accept(p["id"], "oracle-seed")
            r = R.run_one(spec, "H", 100, 2026, idx, timeout=3.0, memory=mem)
            entries["oracle_adapter"] = _summary_from_run(r, "oracle_adapter", "correct reusable adapter injected into memory")
            entries["oracle_adapter"]["adapter_pattern"] = {"family": fam, "numeric_params": nparams}
        else:
            entries["oracle_adapter"] = {"label": "oracle_adapter", "intervention": "correct reusable adapter injected into memory",
                                         "status": "N/A: no matching reusable adapter family exists in Phase24 library",
                                         "strict1000": False, "genuine_hidden_discovery": False, "complete80": False,
                                         "accuracy_pct": None, "coverage_pct": None, "hallucination_pct": None}
        # exact reference ceiling (by definition, not a learner)
        entries["exact_reference_ceiling"] = {"label": "exact_reference_ceiling",
                                              "intervention": "exact reference mechanism (white-box world step)",
                                              "strict1000": True, "genuine_hidden_discovery": True,
                                              "complete80": True, "accuracy_pct": 100.0, "coverage_pct": 100.0,
                                              "hallucination_pct": 0.0, "false_safe": 0, "note": "theoretical ceiling by definition; not achievable without hidden truth"}
        out["cases"].append({"id": eid, "kind": spec["kind"], "level": spec["level"], "entries": entries})
        print("ORACLE", eid, {k: (v.get("strict1000"), v.get("accuracy_pct"), v.get("hallucination_pct")) for k, v in entries.items()}, flush=True)
    out["elapsed_seconds"] = round(time.perf_counter() - t0, 2)
    Path("reports/phase24-mathematical-discovery/raw/oracle_diagnostics.json").write_text(json.dumps(out, indent=1, default=str))
    print("WROTE oracle_diagnostics.json", out["elapsed_seconds"])

if __name__ == "__main__":
    main()
