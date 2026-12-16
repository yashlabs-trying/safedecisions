"""Phase31 fair experiment: sequential probes + action-specific claims vs frozen baselines."""
from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, time, traceback
from collections import Counter
from pathlib import Path
from phase28.bench import worlds
from phase28.discovery import construct_phase28
from phase31.env31 import Phase31Env as IsolatedEnv
from phase30.candidates import FrozenCandidate, DescriptorCandidate
from phase30.verifier import verify_adaptive, build_approvals
from phase30.experiment import audit_candidate, _pred_metrics, _matched_vs, _candidate_alts, historical_worlds, new_worlds as phase30_new_worlds
from phase31.verifier import verify_sequential
from phase31.claims import build_claims, exact_claims, rollout_claims, rollout_exact_claims, claim_run_id
ARMS=("strict_replay_100","top_candidate_84","phase30_adaptive_84_16","seq_phase30_approval_84_16","phase31_claims_phase30_probes_84_16","phase31_full_84_16","phase31_exact_history_84_16")
CLAIM_POLICY_DEFAULT="state"  # overridden by CLI/frozen selection after development
CLAIM_MIN_SUPPORT_DEFAULT=1
NEW_SEED="phase31-action-verification-fresh-v1"

def _policy_kinds(policy):
    if policy in ("obs","suffix1","suffix2","state"): return (policy,)
    if policy=="hier": return ("obs","suffix1","suffix2","state")
    if policy=="hier2": return ("suffix2","state")
    raise ValueError(policy)

def _run_arm_predictions(candidate, tapes, verdict, claims, kinds, exact=False):
    if verdict!="PASSED_TESTS": return [[],[]]
    if claims is not None:
        if exact: return [rollout_exact_claims(candidate,tape,claims) for tape in tapes]
        return [rollout_claims(candidate,tape,claims,kinds) for tape in tapes]
    return [candidate.rollout(tape) for tape in tapes]

def run_world(world, suite, claim_policy=CLAIM_POLICY_DEFAULT, min_support=CLAIM_MIN_SUPPORT_DEFAULT):
    tapes=worlds.W.tapes(world); truth=[worlds.trace(world,s) for s in tapes]; labels=("a","b","c","d")
    rec={"id":world["id"],"family":world["family"],"level":world["level"],"suite":suite,"arms":{}}
    # Strict Replay100
    try:
        envS=IsolatedEnv(world,100); resS=construct_phase28(envS,"opaque",mode="replay",strict=True,action_budget=100); envS.closed=True
        predS=[list(resS.rollout(labels[u] for u in tape)) for tape in tapes]; stS=resS.status; rsS=resS.reason; aS=envS.actions_used()
    except Exception as exc:
        predS=[[],[]]; stS="ERROR"; rsS=str(exc); aS=0
    def add(arm,preds,status,reason,aL,aV,extra=None):
        d={"status":status,"reason":reason,"actions_learning":aL,"actions_verification":aV,"actions_total":aL+aV,
           "preds_len":[len(preds[0]),len(preds[1])],"80":_pred_metrics(preds,truth,80),"1000":_pred_metrics(preds,truth,1000),
           "matched_vs_strict_80":_matched_vs(preds,predS,truth,80),"matched_vs_strict_1000":_matched_vs(preds,predS,truth,1000),
           "prediction_digest":hashlib.sha256(json.dumps(preds).encode()).hexdigest()[:16]}
        if extra: d.update(extra)
        rec["arms"][arm]=d
    add("strict_replay_100",predS,stS,rsS,aS,0)
    # Learn84 once
    try:
        env84=IsolatedEnv(world,100); res84=construct_phase28(env84,"opaque",mode="replay",strict=False,action_budget=84); env84.closed=True
        learn=env84.actions_used(); model=res84.model; cand=FrozenCandidate(model,labels) if model else None
        initial_obs=env84.observe_state(env84.initial())[0]; alts=_candidate_alts(res84,labels,initial_obs) if cand else []
        audit=audit_candidate(world,model)
    except Exception as exc:
        env84=None; res84=None; learn=0; model=None; cand=None; alts=[]; audit={"verdict":"UNRESOLVED","states_explored":0,"reason":f"learn_exception:{type(exc).__name__}"}
    rec["candidate_audit"]=audit; rec["learning_actions"]=learn; rec["candidate_version"]=cand.version if cand else None
    rec["alternatives_used"]=[a.name for a in alts]; rec["claim_policy"]=claim_policy; rec["min_support"]=min_support
    if cand is None:
        for arm in ARMS[1:]: add(arm,[[],[]],"UNKNOWN","no_candidate_model",learn,0,{"verifier_verdict":"UNKNOWN"})
        return rec
    # arm top84
    add("top_candidate_84",[cand.rollout(t) for t in tapes],"PROVISIONAL","no_verification",learn,0,{"verifier_verdict":None})
    # Phase30 adaptive + claims using identical recorded probes (arms C and E)
    envC=env84.clone(); envC.closed=False; budgetC=max(0,min(16,100-envC.actions_used()))
    out30=verify_adaptive(envC,cand,alts,budget=budgetC); envC.closed=True
    predC=[cand.rollout(t) for t in tapes] if out30["verdict"]=="PASSED_TESTS" else [[],[]]
    probeC=hashlib.sha256(json.dumps(out30["logs"],sort_keys=True,default=str).encode()).hexdigest()[:16]
    add("phase30_adaptive_84_16",predC,out30["verdict"],"phase30_adaptive",learn,out30["actions_verification"],
        {"verifier_verdict":out30["verdict"],"probe_digest":probeC,"counterexample":out30["counterexample"],"challenge_count":out30["challenges_executed"]})
    # E: action-specific claims from Phase30 probes
    if out30["verdict"]=="PASSED_TESTS":
        runid=claim_run_id(envC,envC.observe_state(envC.initial())[0])
        cs=build_claims(envC,cand,cand.version,runid,kinds=_policy_kinds(claim_policy),min_support=min_support,learning_edges=learn)
        kinds=_policy_kinds(claim_policy)
        predE=[rollout_claims(cand,t,cs,kinds) for t in tapes]; stE="PASSED_TESTS_CLAIMS"
        extraE={"verifier_verdict":out30["verdict"],"probe_digest":probeC,"claim_counts":cs["counts"],"claim_run_id":runid}
    else:
        predE=[[],[]]; stE=out30["verdict"]; extraE={"verifier_verdict":out30["verdict"],"probe_digest":probeC,"claim_counts":None}
    add("phase31_claims_phase30_probes_84_16",predE,stE,"phase30_probes_action_claims",learn,out30["actions_verification"],extraE)
    # Sequential probes (arms D,F,G share exact same probe trace)
    envQ=env84.clone(); envQ.closed=False; budgetQ=max(0,min(16,100-envQ.actions_used()))
    outQ=verify_sequential(envQ,cand,alts,budget=budgetQ); envQ.closed=True
    predD=[cand.rollout(t) for t in tapes] if outQ["verdict"]=="PASSED_TESTS" else [[],[]]
    probeQ=outQ["probe_trace_digest"]
    add("seq_phase30_approval_84_16",predD,outQ["verdict"],"sequential_unscoped",learn,outQ["actions_verification"],
        {"verifier_verdict":outQ["verdict"],"probe_digest":probeQ,"counterexample":outQ["counterexample"],"n_rounds":outQ["n_rounds"],"all_agree_probes":outQ["all_agree_probes_executed"]})
    # F full: sequential + action-specific claims
    if outQ["verdict"]=="PASSED_TESTS":
        runidQ=claim_run_id(envQ,envQ.observe_state(envQ.initial())[0])
        csQ=build_claims(envQ,cand,cand.version,runidQ,kinds=_policy_kinds(claim_policy),min_support=min_support,learning_edges=learn)
        kinds=_policy_kinds(claim_policy); predF=[rollout_claims(cand,t,csQ,kinds) for t in tapes]
        stF="PASSED_TESTS_CLAIMS"; extraF={"verifier_verdict":outQ["verdict"],"probe_digest":probeQ,"claim_counts":csQ["counts"],"claim_run_id":runidQ}
        exQ=exact_claims(envQ,cand,cand.version,runidQ,learn); predG=[rollout_exact_claims(cand,t,exQ) for t in tapes]; stG="PASSED_TESTS_EXACT"
        extraG={"verifier_verdict":outQ["verdict"],"probe_digest":probeQ,"exact_claim_count":exQ["counts"]["claims"],"claim_run_id":runidQ}
    else:
        predF=[[],[]]; stF=outQ["verdict"]; extraF={"verifier_verdict":outQ["verdict"],"probe_digest":probeQ,"claim_counts":None}
        predG=[[],[]]; stG=outQ["verdict"]; extraG={"verifier_verdict":outQ["verdict"],"probe_digest":probeQ,"exact_claim_count":0}
    add("phase31_full_84_16",predF,stF,"sequential_action_claims",learn,outQ["actions_verification"],extraF)
    add("phase31_exact_history_84_16",predG,stG,"sequential_exact_history",learn,outQ["actions_verification"],extraG)
    return rec

def _job(args):
    world,suite,policy,min_support=args
    try: return run_world(world,suite,policy,min_support)
    except Exception as exc:
        return {"id":world.get("id"),"family":world.get("family"),"level":world.get("level"),"suite":suite,
                "error":f"{type(exc).__name__}:{exc}","trace":traceback.format_exc()[-1500:],"arms":[],
                "candidate_audit":{"verdict":"UNRESOLVED","states_explored":0,"reason":"job_exception"}}

def run_suite(name, wlist, jobs=4, policy=CLAIM_POLICY_DEFAULT, min_support=CLAIM_MIN_SUPPORT_DEFAULT):
    tasks=[(w,name,policy,min_support) for w in wlist]; rows=[]; t0=time.time()
    if jobs<=1:
        for t in tasks: rows.append(_job(t))
    else:
        with mp.get_context("fork").Pool(jobs,maxtasksperchild=50) as pool:
            for r in pool.imap(_job,tasks,chunksize=2):
                rows.append(r)
                if len(rows)%50==0: print(f"{name}: {len(rows)}/{len(tasks)} elapsed={time.time()-t0:.1f}s",flush=True)
    return rows,round(time.time()-t0,2)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--out",required=True); ap.add_argument("--jobs",type=int,default=4)
    ap.add_argument("--claim_policy",default=CLAIM_POLICY_DEFAULT); ap.add_argument("--min_support",type=int,default=CLAIM_MIN_SUPPORT_DEFAULT)
    ap.add_argument("--dev",action="store_true"); ap.add_argument("--limit",type=int,default=0)
    args=ap.parse_args(); out=Path(args.out); out.mkdir(parents=True,exist_ok=False)
    if args.dev:
        hist=historical_worlds(); fresh=phase30_new_worlds(); manifest={"schema":"phase31_dev_manifest_v1","historical_count":len(hist),"phase30_new_count":len(fresh),"claim_policy":args.claim_policy,"min_support":args.min_support}
        if args.limit: hist=hist[:args.limit]; fresh=fresh[:args.limit]
    else:
        hist=historical_worlds(); fresh=watch=None
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from .fresh_worlds import phase31_fresh_worlds, manifest as fresh_manifest
        fresh,families=phase31_fresh_worlds(NEW_SEED,avoid=historical_worlds()+phase30_new_worlds())
        manifest=fresh_manifest(NEW_SEED,fresh,families)
        manifest.update({"historical_count":len(hist),"claim_policy":args.claim_policy,"min_support":args.min_support})
        if args.limit: hist=hist[:args.limit]; fresh=fresh[:args.limit]; families=families[:args.limit]
    (out/"manifest.json").write_text(json.dumps(manifest,indent=1))
    t0=time.time()
    if args.dev:
        hist_rows,he=run_suite("historical",hist,args.jobs,args.claim_policy,args.min_support)
        (out/"historical.jsonl").write_text("\n".join(json.dumps(r) for r in hist_rows))
        new_rows,ne=run_suite("phase30_new",fresh,args.jobs,args.claim_policy,args.min_support)
        (out/"phase30_new.jsonl").write_text("\n".join(json.dumps(r) for r in new_rows))
        summ={"historical_elapsed_s":he,"phase30_new_elapsed_s":ne,"total_elapsed_s":round(time.time()-t0,2),"historical_records":len(hist_rows),"phase30_new_records":len(new_rows)}
    else:
        hist_rows,he=run_suite("historical",hist,args.jobs,args.claim_policy,args.min_support)
        (out/"historical.jsonl").write_text("\n".join(json.dumps(r) for r in hist_rows))
        fresh_rows,fe=run_suite("fresh",fresh,args.jobs,args.claim_policy,args.min_support)
        (out/"fresh.jsonl").write_text("\n".join(json.dumps(r) for r in fresh_rows))
        fam_rows,fame=run_suite("new_families",families,args.jobs,args.claim_policy,args.min_support)
        (out/"new_families.jsonl").write_text("\n".join(json.dumps(r) for r in fam_rows))
        summ={"historical_elapsed_s":he,"fresh_elapsed_s":fe,"new_families_elapsed_s":fame,"total_elapsed_s":round(time.time()-t0,2),"historical_records":len(hist_rows),"fresh_records":len(fresh_rows),"new_families_records":len(fam_rows)}
    (out/"run_summary.json").write_text(json.dumps(summ,indent=1)); print("DONE",summ)
if __name__=="__main__": main()
