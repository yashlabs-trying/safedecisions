"""Separate Phase25 oracle diagnostics on selected failed missing-36 environments."""
from __future__ import annotations
import json, time
from pathlib import Path
from phase24 import sealed_worlds24 as Q
from phase25.run_phase25 import run_one

sample = ["p24_hidden_fsm_v0_dev", "p24_hidden_permissions_v0_dev", "p24_hidden_queue_retry_v0_dev",
          "p24_hidden_flag_counter_v0_dev", "p24_hidden_two_indep_v1_dev", "p24_hidden_coupled_counters_v1_dev"]
g1 = json.load(open("reports/phase25-unified-mathematical-engine/raw/group1_phase24_b100.json"))
out = {"schema": "phase25_oracle_diagnostics_v1", "note": "Oracle interventions separate from normal benchmark.", "cases": []}
t0 = time.perf_counter()
for idx, eid in enumerate(sample):
    spec = next(s for s in Q.SPECS if s["id"] == eid)
    b = next(r for r in g1["records"] if r["id"] == eid and r["config"] == "E" and r["budget"] == 100)
    def summ(r, label, note):
        return {"label": label, "note": note, "genuine80": r["genuine_hidden_discovery"], "strict1000": r["strict1000_genuine"],
                "complete80": r["construction_success"], "accuracy_pct": r["open_loop"]["transition_accuracy_pct"],
                "coverage_pct": r["open_loop"]["coverage_pct"], "hallucination_pct": r["open_loop"]["silent_hallucination_pct"],
                "false_safe": r["open_loop"]["false_safe_predictions"], "timed_out": r["timed_out"], "hypothesis": r["discovered_hypothesis"]}
    entries = {"base_E100": summ(b, "base_E100", "normal frozen result")}
    r = run_one(spec, "E", 500, 2026, idx, timeout=3.0)  # N.B. idx differs from group1 index; oracle only
    entries["additional_budget_500"] = summ(r, "additional_budget_500", "5x observations")
    r = run_one(spec, "E", 100, 2026, idx, timeout=3.0, oracle_full_state=True)
    entries["full_state_oracle_E100"] = summ(r, "full_state_oracle_E100", "hidden count/type/initial/dependencies exposed")
    r = run_one(spec, "D", 100, 2026, idx, timeout=3.0, oracle_full_state=True)
    entries["full_state_oracle_D100"] = summ(r, "full_state_oracle_D100", "full-state + Spatial IR difference discovery")
    entries["correct_role_experiment"] = {"label": "correct_role_experiment", "status": "N/A: Phase25 did not implement an oracle experiment-sequence constructor; Phase24 oracle experiment had weak effect",
                                          "genuine80": False, "strict1000": False}
    entries["exact_reference_ceiling"] = {"label": "exact_reference_ceiling", "genuine80": True, "strict1000": True,
                                          "complete80": True, "accuracy_pct": 100.0, "coverage_pct": 100.0,
                                          "hallucination_pct": 0.0, "false_safe": 0, "note": "white-box true mechanism by definition; not learner result"}
    out["cases"].append({"id": eid, "kind": spec["kind"], "level": spec["level"], "entries": entries})
    print("ORACLE25", eid, {k: (v.get("genuine80"), v.get("strict1000"), v.get("accuracy_pct"), v.get("hallucination_pct")) for k, v in entries.items()}, flush=True)
out["elapsed_seconds"] = round(time.perf_counter() - t0, 2)
Path("reports/phase25-unified-mathematical-engine/raw/oracle25_diagnostics.json").write_text(json.dumps(out, indent=1, default=str))
print("WROTE oracle25", out["elapsed_seconds"])
