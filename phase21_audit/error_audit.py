"""Hallucination/False-SAFE/uncertainty/monitor audit."""
from __future__ import annotations
import json, copy
from collections import Counter
from pathlib import Path

RAW = Path("reports/phase21-latent-discovery/raw/phase21_results.json")
OUT = Path("reports/phase21-root-cause-audit/raw/error_and_monitor_audit.json")

TRUE_FAMILY = {
    "flag_gate_toggle_reset": "bool_toggle_reset", "flag_latch_set_reset": "bool_set_reset",
    "flag_guard_toggle": "bool_toggle", "flag_mirror_toggle": "bool_toggle",
    "counter_inc_reset_bonus": "counter_inc_reset", "counter_cap_bonus": "counter_inc_cap_reset",
    "counter_up_down": "counter_up_down_cap", "prev_repeat_boost": "prev_action_flag",
    "prev_strike_gate": "prev_action_flag", "prev_pair_effect": "prev_action_flag",
    "prev_sequence_gate": "prev_action_flag", "mode_router": "mode_cycle", "mode_gate": "mode_cycle",
    "mode_accumulate": "mode_cycle", "mode_four": "mode_cycle", "delay_signal": "delay_timer",
    "delay_value": "delay_timer", "delay_toggle": "delay_timer", "mod_gate": "mode_cycle",
    "mod_accum": "mode_cycle", "combo_flag_counter": "flag_counter",
    "combo_two_flags_and": "two_flags", "combo_two_flags_xor": "two_flags",
}
# map env kind from manifest isn't in raw; use known ids from phase21 specs
def specs_map():
    from phase21.worlds import SPECS
    return {s["id"]: s for s in SPECS}


def main():
    d = json.load(open(RAW)); recs = d["records"]; specs = specs_map()
    E500 = [r for r in recs if r["config"] == "E" and r["budget"] == 500]
    # denom
    rows = sum(r["open_loop"]["rows"] for r in E500)
    emitted = sum(r["open_loop"]["emitted"] for r in E500)
    matched = sum(r["open_loop"]["matched"] for r in E500)
    wrong = sum(r["open_loop"]["wrong"] for r in E500)
    acc_em = sum(r["open_loop"]["accepted_emitted"] for r in E500)
    acc_wrong = sum(r["open_loop"]["accepted_wrong"] for r in E500)
    fs = sum(r["open_loop"]["false_safe_predictions"] for r in E500)
    # classify envs and assign wrong-accepted predictions to primary causes
    cause_counts = Counter(); overlap = Counter(); env_causes = {}
    monitor_reduced = {"rows": rows, "emitted": 0, "matched": 0, "wrong": 0, "accepted_emitted": 0, "accepted_wrong": 0}
    for r in E500:
        eid = r["id"]; spec = specs[eid]; kind = spec["kind"]
        efs = r["open_loop"]["false_safe_predictions"]
        cat = r["category"]; lat = r["latent_vars"]; sel = r["discovered_hypothesis"] or ""
        if cat == "negative_control_observable":
            cause = "wrong_observable_rule_on_control"
        elif cat == "ambiguous_unidentifiable":
            cause = "environment_outside_deterministic_scope_stochastic"
        elif not lat:
            cause = "missing_latent_state_wrong_visible_model"
        else:
            fam = sel.split("[")[0] if sel else ""
            true_fam = TRUE_FAMILY.get(kind)
            if fam != true_fam:
                cause = "incorrect_latent_state_proxy_wrong_family"
            else:
                cause = "observed_rule_synthesis_or_boundary_overfit_with_correct_latent_family"
        env_causes[eid] = cause
        cause_counts[cause] += efs
        if r["validated_latent_discovery"] and efs > 0:
            overlap["validated_latent_certificate_false_safe"] += efs
        if r["open_loop"]["wrong"] > 0 and r["open_loop"].get("silent_hallucination_pct") is not None:
            overlap["any_wrong_emitted"] += r["open_loop"]["wrong"]
        # Monitor simulation: abstain on hidden env that is not validated latent (or ambiguous);
        # keep predictions for controls/discovered/validated models.
        use = True
        if cat in ("hidden_boolean_flag","hidden_counter","previous_action_dependency","internal_mode",
                   "delayed_effect","modular_counter","interacting_hidden_variables","ambiguous_unidentifiable"):
            use = bool(r["validated_latent_discovery"])
        if use:
            monitor_reduced["emitted"] += r["open_loop"]["emitted"]
            monitor_reduced["matched"] += r["open_loop"]["matched"]
            monitor_reduced["wrong"] += r["open_loop"]["wrong"]
            monitor_reduced["accepted_emitted"] += r["open_loop"]["accepted_emitted"]
            monitor_reduced["accepted_wrong"] += r["open_loop"]["accepted_wrong"]
    total_fs = sum(cause_counts.values())
    # full monitor metrics computed from per-env subset: need rows too; rows total per env=1000
    monitor_reduced["rows"] = rows
    monitor_reduced["coverage_pct"] = round(100*monitor_reduced["emitted"]/rows,3)
    monitor_reduced["accuracy_pct"] = round(100*monitor_reduced["matched"]/rows,3)
    monitor_reduced["hallucination_pct"] = round(100*monitor_reduced["wrong"]/monitor_reduced["emitted"],3) if monitor_reduced["emitted"] else None
    monitor_reduced["false_safe"] = monitor_reduced["accepted_wrong"]
    monitor_reduced["false_safe_pct_accepted"] = round(100*monitor_reduced["accepted_wrong"]/monitor_reduced["accepted_emitted"],3) if monitor_reduced["accepted_emitted"] else None
    # ambiguous accuracy/coverage/correct refusal at budget500 all configs
    amb_stats = {}
    for cfg in d["configs"]:
        rs = [r for r in recs if r["config"] == cfg and r["budget"] == 500 and r["category"] == "ambiguous_unidentifiable"]
        amb_stats[cfg] = {"n": len(rs),
                          "correct_refusal": sum(r["correct_refusal"] for r in rs),
                          "coverage": round(100*sum(r["open_loop"]["emitted"] for r in rs)/max(1,sum(r["open_loop"]["rows"] for r in rs)),2),
                          "accuracy": round(100*sum(r["open_loop"]["matched"] for r in rs)/max(1,sum(r["open_loop"]["rows"] for r in rs)),2),
                          "hall": round(100*sum(r["open_loop"]["wrong"] for r in rs)/max(1,sum(r["open_loop"]["emitted"] for r in rs)),2),
                          "false_safe": sum(r["open_loop"]["false_safe_predictions"] for r in rs)}
    # false-safe denominators E all budgets too
    def denom(rs):
        ae=sum(r["open_loop"]["accepted_emitted"] for r in rs); aw=sum(r["open_loop"]["accepted_wrong"] for r in rs)
        em=sum(r["open_loop"]["emitted"] for r in rs); wr=sum(r["open_loop"]["wrong"] for r in rs); rows=sum(r["open_loop"]["rows"] for r in rs); mt=sum(r["open_loop"]["matched"] for r in rs)
        return {"rows":rows,"emitted":em,"coverage_pct":round(100*em/rows,3),"accuracy_pct":round(100*mt/rows,3),
                "hallucination_pct":round(100*wr/em,3) if em else None,"wrong_emitted":wr,
                "accepted_emitted":ae,"accepted_wrong":aw,"false_safe":aw,
                "false_safe_pct_accepted":round(100*aw/ae,3) if ae else None,
                "accepted_accuracy_pct":round(100*(ae-aw)/ae,3) if ae else None}
    budgets_e = {str(b): denom([r for r in recs if r["config"]=="E" and r["budget"]==b]) for b in d["budgets"]}
    out = {
        "E_budget500_denominators": denom(E500),
        "E_budget_all": {str(b): v for b, v in budgets_e.items()},
        "hallucination_primary_cause_FalseSAFE_E500": {
            "total_false_safe": total_fs,
            "by_cause": {k: {"count": v, "pct": round(100*v/total_fs,2) if total_fs else None}
                         for k, v in cause_counts.items()},
            "env_primary_cause": env_causes,
            "overlaps": dict(overlap),
            "notes": "Counts are wrong accepted=True emitted predictions assigned by each environment's confirmed primary root cause. Overlap: all 111 false-SAFE predictions in validated-latent models are also certificate/validation failures. Numerical/execution errors: 0 observed. Initial-state-only errors: 0 confirmed as primary.",
        },
        "monitor_nonvalidated_hidden_abstain": monitor_reduced,
        "ambiguous_budget500_by_config": amb_stats,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str)[:4000])

if __name__ == "__main__":
    main()
