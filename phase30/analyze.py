"""Independent analysis of Phase30 per-world results: coverage, errors, matched coverage, bootstrap CIs, audit counts."""
from __future__ import annotations
import json, random, statistics
from collections import Counter, defaultdict
from pathlib import Path
ARMS=("strict_replay_100","top_candidate_84","fixed_84_16","adaptive_84_16","adaptive_scoped_exact_84_16","adaptive_scoped_generalized_84_16")
def load(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
def suite_summary(rows):
    out={"n_worlds":len(rows)}
    for arm in ARMS:
        a=[r["arms"][arm] for r in rows if arm in r.get("arms",{})]
        if not a: continue
        rec={"n":len(a)}
        for h in ("80","1000"):
            ans=sum(x[h]["answered"] for x in a); wrong=sum(x[h]["wrong"] for x in a); exact=sum(x[h]["exact"] for x in a)
            rec[h]={"answered":ans,"wrong":wrong,"exact":exact,"coverage_pct":round(100*ans/(2*int(h)*len(a)),4),"error_pct_answered":round(100*wrong/ans,4) if ans else None}
        rec["statuses"]=dict(Counter(x["status"] for x in a))
        rec["actions_total_sum"]=sum(x["actions_total"] for x in a); rec["actions_total_max"]=max(x["actions_total"] for x in a)
        rec["actions_learning_sum"]=sum(x["actions_learning"] for x in a); rec["actions_verification_sum"]=sum(x["actions_verification"] for x in a); rec["actions_verification_mean"]=round(sum(x["actions_verification"] for x in a)/len(a),3)
        rec["budget_leq100"]=all(x["actions_total"]<=100 for x in a)
        out[arm]=rec
    return out
def matched_summary(rows, horizon):
    out={}
    for arm in ARMS[1:]:
        # use worlds where arm and strict available and matched_answered > 0
        per=[]
        for r in rows:
            if arm not in r.get("arms",{}) or "strict_replay_100" not in r.get("arms",{}): continue
            m=r["arms"][arm].get(f"matched_vs_strict_{horizon}")
            if m and m["matched_answered"]>0:
                ma=m["matched_answered"]; aw=m["arm_wrong"]; sw=m["strict_wrong"]
                per.append((ma,aw,sw,r["id"]))
        if not per: continue
        ma=sum(x[0] for x in per); aw=sum(x[1] for x in per); sw=sum(x[2] for x in per)
        diffs=[100.0*(x[1]-x[2])/x[0] for x in per]
        rng=random.Random(303030); boots=[]
        n=len(diffs)
        for _ in range(4000):
            s=0.0
            for _ in range(n): s+=diffs[rng.randrange(n)]
            boots.append(s/n)
        boots.sort()
        out[arm]={"worlds_with_matched":n,"matched_answered":ma,"arm_wrong":aw,"strict_wrong":sw,
                  "arm_error_pct":round(100*aw/ma,4) if ma else None,"strict_error_pct":round(100*sw/ma,4) if ma else None,
                  "diff_pp_mean_world":round(sum(diffs)/len(diffs),4),"diff_pp_median_world":round(statistics.median(diffs),4),
                  "bootstrap_ci95_pp":[round(boots[int(0.025*len(boots))],4),round(boots[int(0.975*len(boots))-1],4)],
                  "worlds_arm_better":sum(1 for x in per if x[1]<x[2]),"worlds_strict_better":sum(1 for x in per if x[1]>x[2]),"worlds_tied":sum(1 for x in per if x[1]==x[2]),
                  "raw_total_diff_pp":round(100*(aw-sw)/ma,4) if ma else None}
    return out
def audit_summary(rows):
    c=Counter(r.get("candidate_audit",{}).get("verdict") for r in rows)
    ver={}
    for arm in ("fixed_84_16","adaptive_84_16","adaptive_scoped_exact_84_16","adaptive_scoped_generalized_84_16"):
        caught=passed_wrong=rejected_correct=0; tested=0; unresolved=0
        for r in rows:
            av=r.get("candidate_audit",{}).get("verdict"); armr=r.get("arms",{}).get(arm)
            if not armr: continue
            verdict=armr.get("verifier_verdict") or armr.get("status")
            if verdict=="REFUTED": tested+=1
            if av=="INCORRECT":
                if verdict=="REFUTED": caught+=1
                elif verdict=="PASSED_TESTS": passed_wrong+=1
            elif av=="CORRECT":
                if verdict=="REFUTED": rejected_correct+=1
            elif av in ("UNRESOLVED","NO_MODEL"):
                unresolved+=1
        ver[arm]={"caught_wrong":caught,"passed_wrong":passed_wrong,"rejected_correct":rejected_correct,"audit_unresolved_or_no_model":unresolved,"refuted_total":tested}
    return {"audit_verdict_counts":dict(c),"verifier_vs_audit":ver}
def failure_categories(rows,arm):
    cats=defaultdict(lambda:{"worlds":0,"wrong80":0,"wrong1000":0,"examples":[]})
    for r in rows:
        a=r.get("arms",{}).get(arm)
        if not a: continue
        status=a.get("status"); av=r.get("candidate_audit",{}).get("verdict")
        if a["80"]["wrong"]==0 and a["80"]["exact"]==1: continue
        if status in ("UNKNOWN","UNKNOWN_NO_MODEL","NO_MODEL") or "UNKNOWN" in str(status) or a.get("verifier_verdict") in ("UNKNOWN",None):
            cat="no_candidate_or_strict_abstain" if "strict" in arm else "no_candidate_or_verifier_unknown"
        elif a.get("verifier_verdict")=="REFUTED": cat="candidate_refuted_safe_abstain"
        elif status.startswith("PASSED_TESTS") and a["80"]["wrong"]>0: cat="passed_tests_but_wrong_emitted"
        elif a["80"]["exact"]==0: cat="incomplete_or_wrong_without_refutation"
        else: cat="other"
        c=cats[cat]; c["worlds"]+=1; c["wrong80"]+=a["80"]["wrong"]; c["wrong1000"]+=a["1000"]["wrong"]
        if len(c["examples"])<3 and (a["80"]["wrong"]>0 or status not in ("UNKNOWN",)):
            c["examples"].append({"id":r["id"],"family":r["family"],"level":r["level"],"status":status,"verifier_verdict":a.get("verifier_verdict"),"audit":r.get("candidate_audit"),"wrong80":a["80"]["wrong"],"wrong1000":a["1000"]["wrong"],"actions_total":a["actions_total"],"counterexample":a.get("counterexample")})
    return dict(cats)
def main():
    raw=Path("reports/phase30-independent-verifier/raw/run")
    hist=load(raw/"historical.jsonl"); new=load(raw/"new.jsonl")
    out={"schema":"phase30_analysis_v1","historical":suite_summary(hist),"new":suite_summary(new),
         "matched_new_80":matched_summary(new,"80"),"matched_new_1000":matched_summary(new,"1000"),
         "matched_historical_80":matched_summary(hist,"80"),"matched_historical_1000":matched_summary(hist,"1000"),
         "audit_historical":audit_summary(hist),"audit_new":audit_summary(new),
         "failure_categories_new":{arm:failure_categories(new,arm) for arm in ARMS},
         "failure_categories_historical":{arm:failure_categories(hist,arm) for arm in ARMS},
         "primary_win_check":{}}
    # Primary win predeclared: new suite, arm vs Strict at 80 steps: overall error among answered lower AND coverage >= strict AND budget <=100.
    s=new_suite=new_suite=new
    # strict summary
    strict=out["new"]["strict_replay_100"]
    for arm in ARMS:
        a=out["new"][arm]
        overall = (a["80"]["error_pct_answered"] is not None and strict["80"]["error_pct_answered"] is not None and a["80"]["error_pct_answered"] < strict["80"]["error_pct_answered"])
        matched_arm=out["matched_new_80"].get(arm)
        matched_win = (matched_arm is not None and matched_arm["raw_total_diff_pp"] < 0)
        cov_ok = a["80"]["coverage_pct"] >= strict["80"]["coverage_pct"]
        budget_ok = a["budget_leq100"]
        out["primary_win_check"][arm]={"overall_error_lower":bool(overall),"matched_prefix_error_lower":bool(matched_win),
            "coverage_at_least_strict":bool(cov_ok),"budget_ok":bool(budget_ok),
            "primary_win":bool(overall and cov_ok and budget_ok)}
    Path("reports/phase30-independent-verifier/analysis.json").write_text(json.dumps(out,indent=1,default=str))
    print(json.dumps({k:out[k] for k in ["primary_win_check","audit_new"]},indent=1)[:4000])
    print('NEW SUMMARY'); print(json.dumps(out["new"],indent=1)[:5000])
    print('MATCHED NEW80'); print(json.dumps(out["matched_new_80"],indent=1))
if __name__=="__main__": main()
