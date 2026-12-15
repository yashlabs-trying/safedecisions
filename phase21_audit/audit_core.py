"""Phase 21-Q raw evidence verification and structured fact extraction. Read-only."""
from __future__ import annotations
import json, statistics
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path("reports/phase21-latent-discovery/raw")
OUT = Path("reports/phase21-root-cause-audit/raw")
HIDDEN_CATS = [
    "hidden_boolean_flag","hidden_counter","previous_action_dependency","internal_mode",
    "delayed_effect","modular_counter","interacting_hidden_variables",
]


def pct(k,n): return None if not n else round(100*k/n,3)
def median(v):
    v=[x for x in v if isinstance(x,(int,float))]
    return statistics.median(v) if v else None

def load():
    return json.load(open(BASE/"phase21_results.json"))

def main():
    d=load(); recs=d["records"]
    by={(r["id"],r["config"],r["budget"]):r for r in recs}
    envs=d["manifest"]["environments"]
    hidden=[e for e in envs if e["category"] not in ("negative_control_observable","ambiguous_unidentifiable")]
    dethidden=[e for e in hidden]
    amb=[e for e in envs if e["category"]=="ambiguous_unidentifiable"]
    controls=[e for e in envs if e["category"]=="negative_control_observable"]
    facts={"record_count":len(recs),"budgets":d["budgets"],"configs":d["configs"],
           "env_count":len(envs),"hidden_det_count":len(dethidden),"ambiguous_count":len(amb),
           "control_count":len(controls),"split_counts":Counter(e["split"] for e in envs),
           "elapsed_seconds":d["elapsed_seconds"]}
    # per config/budget verification
    table={}
    for cfg in d["configs"]:
        for b in d["budgets"]:
            rs=[r for r in recs if r["config"]==cfg and r["budget"]==b]
            gen=[r for r in rs if r["genuine_hidden_discovery"]]
            gen1000=[r for r in gen if r["open_loop_horizons"].get("1000",{}).get("complete")]
            table[f"{cfg}:{b}"]={
                "n":len(rs),"genuine80":len(gen),"genuine1000":len(gen1000),
                "success":sum(r["construction_success"] for r in rs),
                "coverage":pct(sum(r["open_loop"]["emitted"] for r in rs),sum(r["open_loop"]["rows"] for r in rs)),
                "accuracy":pct(sum(r["open_loop"]["matched"] for r in rs),sum(r["open_loop"]["rows"] for r in rs)),
                "hall":pct(sum(r["open_loop"]["wrong"] for r in rs),sum(r["open_loop"]["emitted"] for r in rs)),
                "false_safe":sum(r["open_loop"]["false_safe_predictions"] for r in rs),
                "accepted_emitted":sum(r["open_loop"]["accepted_emitted"] for r in rs),
                "cpu":round(sum(r["cpu_seconds_total"] for r in rs),3),
                "timeouts":sum(r["timed_out"] for r in rs),
                "errors":sum(1 for r in rs if r["error"]),
            }
    facts["table"]=table
    # E budget 500 focus
    focus={"E":{}, "D":{}}
    for cfg in ("D","E"):
        for split in ("dev","holdout","all"):
            rs=[by[(e["id"],cfg,500)] for e in dethidden if split=="all" or e["split"]==split]
            gen=[r for r in rs if r["genuine_hidden_discovery"]]
            gen1000=[r for r in gen if r["open_loop_horizons"].get("1000",{}).get("complete")]
            undis=[r for r in rs if not r["genuine_hidden_discovery"]]
            focus[cfg][split]={
                "n":len(rs),"genuine80":len(gen),"genuine1000":len(gen1000),
                "success":sum(r["construction_success"] for r in rs),
                "genuine_ids":[r["id"] for r in gen],
                "genuine1000_ids":[r["id"] for r in gen1000],
                "genuine80_not1000_ids":[r["id"] for r in gen if not r["open_loop_horizons"].get("1000",{}).get("complete")],
                "undiscovered":[{"id":r["id"],"split":r["split"],"category":r["category"],
                                 "earliest_failure":r["earliest_failure"],"error":r["error"],
                                 "first_contradiction":r["first_contradiction_action"],
                                 "need_state":r["need_state_recognized_action"],
                                 "first_hypothesis":r["first_hypothesis_action"],
                                 "first_consistent":r["first_consistent_hypothesis_action"],
                                 "validated":r["validated_latent_discovery"],
                                 "selected":r["discovered_hypothesis"],
                                 "h80":r["open_loop_horizons"].get("80",{}).get("transition_accuracy_pct"),
                                 "h1000":r["open_loop_horizons"].get("1000",{}).get("transition_accuracy_pct")}
                                for r in undis],
            }
    facts["focus"]=focus
    # wrong proxies = discovered80 but not1000, E budget500
    proxies=[]
    for cfg in ("D","E"):
        for r in recs:
            if r["config"]==cfg and r["budget"]==500 and r["genuine_hidden_discovery"] and not r["open_loop_horizons"].get("1000",{}).get("complete"):
                proxies.append({"config":cfg,"id":r["id"],"split":r["split"],"category":r["category"],
                                "selected":r["discovered_hypothesis"],"latent_vars":r["latent_vars"],
                                "first_validated_action":r["first_validated_action"],
                                "first_error":r["open_loop"].get("first_emitted_error"),
                                "h80":r["open_loop_horizons"].get("80",{}).get("transition_accuracy_pct"),
                                "h1000":r["open_loop_horizons"].get("1000",{}).get("transition_accuracy_pct"),
                                "learned_rule":r["learned_rule_summary"]})
    facts["wrong_proxies_budget500"]=proxies
    # all budget500 E failures (incl controls/amb)
    b500E=[r for r in recs if r["config"]=="E" and r["budget"]==500]
    facts["E_budget500_all"]={
        "n":len(b500E),"success":sum(r["construction_success"] for r in b500E),
        "failures":[{"id":r["id"],"category":r["category"],"split":r["split"],
                     "genuine":r["genuine_hidden_discovery"],"construction":r["construction_success"],
                     "earliest_failure":r["earliest_failure"],"error":r["error"],
                     "validated":r["validated_latent_discovery"],"selected":r["discovered_hypothesis"],
                     "h80":r["open_loop_horizons"].get("80",{}).get("transition_accuracy_pct"),
                     "h1000":r["open_loop_horizons"].get("1000",{}).get("transition_accuracy_pct"),
                     "coverage":r["open_loop"]["coverage_pct"],"hall":r["open_loop"]["silent_hallucination_pct"]}
                    for r in b500E if not r["construction_success"]],
    }
    # all configs totals
    cfg_totals={}
    for cfg in d["configs"]:
        rs=[r for r in recs if r["config"]==cfg]
        cfg_totals[cfg]={"n":len(rs),"genuine80":sum(r["genuine_hidden_discovery"] for r in rs),
                         "genuine1000":sum(1 for r in rs if r["genuine_hidden_discovery"] and r["open_loop_horizons"].get("1000",{}).get("complete")),
                         "success":sum(r["construction_success"] for r in rs),
                         "accuracy":pct(sum(r["open_loop"]["matched"] for r in rs),sum(r["open_loop"]["rows"] for r in rs)),
                         "coverage":pct(sum(r["open_loop"]["emitted"] for r in rs),sum(r["open_loop"]["rows"] for r in rs)),
                         "hall":pct(sum(r["open_loop"]["wrong"] for r in rs),sum(r["open_loop"]["emitted"] for r in rs)),
                         "false_safe":sum(r["open_loop"]["false_safe_predictions"] for r in rs),
                         "cpu":round(sum(r["cpu_seconds_total"] for r in rs),3),
                         "timeouts":sum(r["timed_out"] for r in rs),"errors":sum(1 for r in rs if r["error"])}
    facts["config_totals"]=cfg_totals
    # crashes/timeouts
    errs=[r for r in recs if r["error"] or r["timed_out"]]
    facts["errors_timeouts"]=[{"id":r["id"],"config":r["config"],"budget":r["budget"],"split":r["split"],
                               "category":r["category"],"error":r["error"],"timed_out":r["timed_out"],
                               "actions":r["discovery_actions"],"earliest_failure":r["earliest_failure"],
                               "genuine":r["genuine_hidden_discovery"],"success":r["construction_success"],
                               "metrics_keys":sorted(r["metrics"].keys())} for r in errs]
    facts["error_counts"]=Counter(r["error"].split(":")[0] for r in errs if r["error"])
    # failure classes at budget500 E nonamb hidden/control
    facts["failure_class_counts"]=Counter(r["earliest_failure"] for r in b500E if not r["genuine_hidden_discovery"])
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"verified_facts.json").write_text(json.dumps(facts,indent=1,default=str))
    # concise markdown table fragment
    lines=[]
    for cfg in d["configs"]:
        for b in d["budgets"]:
            v=table[f"{cfg}:{b}"]
            lines.append(f"| {cfg} | {b} | {v['genuine80']} | {v['genuine1000']} | {v['success']}/{v['n']} | {v['accuracy']} | {v['coverage']} | {v['hall']} | {v['false_safe']} |")
    (OUT/"verified_tables.md").write_text("\n".join(lines)+"\n")
    print("verified facts written")
    print("E500 all failure classes:",facts["failure_class_counts"])
    print("E500 all failures:",len(facts["E_budget500_all"]["failures"]))
    for cfg in ("D","E"):
        print(cfg,"all",focus[cfg]["all"]["genuine80"],"1000",focus[cfg]["all"]["genuine1000"],"undis",[x["id"] for x in focus[cfg]["all"]["undiscovered"]])
    print("E wrong proxies 80not1000:",[p["id"] for p in proxies if p["config"]=="E"])
    print("D wrong proxies 80not1000:",[p["id"] for p in proxies if p["config"]=="D"])

if __name__=="__main__":
    main()
