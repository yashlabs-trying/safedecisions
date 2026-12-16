from __future__ import annotations
import json, random, statistics, sys
from pathlib import Path
from collections import Counter
ARMS=("strict_replay_100","top_candidate_84","phase30_adaptive_84_16","seq_phase30_approval_84_16","phase31_claims_phase30_probes_84_16","phase31_full_84_16","phase31_exact_history_84_16")
def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def summarize(rows):
    out={"n_worlds":len(rows)}
    strict=next((r for r in rows if "strict_replay_100" in r.get("arms",{})),None)
    for arm in ARMS:
        aa=[r["arms"][arm] for r in rows if arm in r.get("arms",{})]
        if not aa: continue
        d={"n":len(aa)}
        for h in ("80","1000"):
            ans=sum(x[h]["answered"] for x in aa); wr=sum(x[h]["wrong"] for x in aa); ex=sum(x[h]["exact"] for x in aa)
            d[h]={"answered":ans,"wrong":wr,"exact":ex,"coverage_pct":round(100*ans/(2*int(h)*len(aa)),4),"error_pct_answered":round(100*wr/ans,4) if ans else None}
        d["statuses"]=dict(Counter(x["status"] for x in aa)); d["actions_total_max"]=max(x["actions_total"] for x in aa)
        d["actions_verification_mean"]=round(sum(x["actions_verification"] for x in aa)/len(aa),3)
        d["budget_leq100"]=all(x["actions_total"]<=100 for x in aa)
        out[arm]=d
    return out
def matched(rows,h):
    out={}
    for arm in ARMS[1:]:
        per=[]
        for r in rows:
            if "strict_replay_100" not in r.get("arms",{}) or arm not in r.get("arms",{}): continue
            m=r["arms"][arm].get(f"matched_vs_strict_{h}")
            if m and m["matched_answered"]>0:
                per.append((m["matched_answered"],m["arm_wrong"],m["strict_wrong"],r["id"]))
        if not per: continue
        ma=sum(x[0] for x in per); aw=sum(x[1] for x in per); sw=sum(x[2] for x in per)
        diffs=[100.0*(x[1]-x[2])/x[0] for x in per]
        rng=random.Random(303030); boots=[]; n=len(diffs)
        for _ in range(4000):
            s=0.0
            for _ in range(n): s+=diffs[rng.randrange(n)]
            boots.append(s/n)
        boots.sort()
        out[arm]={"worlds":n,"matched_answered":ma,"arm_wrong":aw,"strict_wrong":sw,"arm_error_pct":round(100*aw/ma,4) if ma else None,"strict_error_pct":round(100*sw/ma,4) if ma else None,
                  "diff_pp_mean_world":round(sum(diffs)/len(diffs),4),"bootstrap_ci95_pp":[round(boots[int(0.025*len(boots))],4),round(boots[int(0.975*len(boots))-1],4)],
                  "raw_total_diff_pp":round(100*(aw-sw)/ma,4) if ma else None,"worlds_arm_better":sum(1 for x in per if x[1]<x[2]),"worlds_strict_better":sum(1 for x in per if x[1]>x[2]),"worlds_tied":sum(1 for x in per if x[1]==x[2])}
    return out
def audits(rows):
    c=Counter(r.get("candidate_audit",{}).get("verdict") for r in rows)
    v={}
    for arm in ("phase30_adaptive_84_16","seq_phase30_approval_84_16","phase31_claims_phase30_probes_84_16","phase31_full_84_16","phase31_exact_history_84_16"):
        caught=passed=rejc=0
        for r in rows:
            ar=r.get("arms",{}).get(arm); av=r.get("candidate_audit",{}).get("verdict")
            if not ar: continue
            verdict=ar.get("verifier_verdict") or ar.get("status")
            # base verdict names PASSED_TESTS or refuted; claims arms status PASSED_TESTS_CLAIMS but verifier_verdict holds REFUTED/PASSED_TESTS
            if verdict=="REFUTED":
                if av=="INCORRECT": caught+=1
                elif av=="CORRECT": rejc+=1
            elif verdict=="PASSED_TESTS":
                if av=="INCORRECT": passed+=1
        v[arm]={"caught_wrong":caught,"passed_wrong":passed,"rejected_correct":rejc}
    return {"audit_verdict_counts":dict(c),"verifier_vs_audit":v}
def main():
    raw=Path(sys.argv[1]); outpath=Path(sys.argv[2]) if len(sys.argv)>2 else raw/"analysis.json"
    out={"schema":"phase31_analysis_v1","claim_policy":sys.argv[3] if len(sys.argv)>3 else None,"summary":{}}
    for fn in ("historical","phase30_new","fresh","new_families"):
        p=raw/f"{fn}.jsonl"
        if p.exists():
            rows=load(p); out[fn]=summarize(rows); out[f"{fn}_audit"]=audits(rows)
            out[f"{fn}_matched80"]=matched(rows,"80"); out[f"{fn}_matched1000"]=matched(rows,"1000")
    # primary win on fresh if exists
    if "fresh" in out:
        st=out["fresh"]["strict_replay_100"]; win={}
        for arm in ARMS:
            a=out["fresh"][arm]; m=out["fresh_matched80"].get(arm)
            overall_ok=(a["80"]["error_pct_answered"] is not None and st["80"]["error_pct_answered"] is not None and a["80"]["error_pct_answered"]<st["80"]["error_pct_answered"])
            cov_ok=a["80"]["coverage_pct"]>=st["80"]["coverage_pct"]; bud_ok=a["budget_leq100"]
            matched_ok=(m is not None and m["raw_total_diff_pp"]<0)
            win[arm]={"overall_error_lower":bool(overall_ok),"coverage_at_least_strict":bool(cov_ok),"budget_ok":bool(bud_ok),"matched_error_lower":bool(matched_ok),"primary_win":bool(overall_ok and cov_ok and bud_ok)}
        out["primary_win_check"]=win
    Path(outpath).write_text(json.dumps(out,indent=1,default=str))
    for suite in ("historical","phase30_new","fresh","new_families"):
        if suite not in out: continue
        print("===",suite)
        for arm in ARMS:
            if arm in out[suite]:
                a=out[suite][arm]; print(arm,a["80"],a["1000"]["exact"],"actsmax",a["actions_total_max"],"ver",a["actions_verification_mean"],a["statuses"])
        print("audit",out[f"{suite}_audit"])
        print("matched80",out[f"{suite}_matched80"])
    if "primary_win_check" in out: print("WIN",out["primary_win_check"])
if __name__=="__main__": main()
