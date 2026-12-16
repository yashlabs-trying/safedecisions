"""Extract replayable representative failure traces from Phase30 raw records."""
from __future__ import annotations
import json
from pathlib import Path
from collections import defaultdict
from phase30.experiment import historical_worlds, new_worlds
OUT=Path('reports/phase30-independent-verifier/traces'); OUT.mkdir(parents=True,exist_ok=True)
def load(p): return {r['id']:r for r in (json.loads(l) for l in Path(p).read_text().splitlines() if l.strip())}
def wmap(): return {w['id']:w for w in historical_worlds()+new_worlds()}
def main():
    raw=Path('reports/phase30-independent-verifier/raw/run')
    hist=load(raw/'historical.jsonl'); new=load(raw/'new.jsonl'); worlds=wmap(); allr={**hist,**new}
    traces={}
    def add(key, rid, note):
        if rid is None: traces[key]={'note':note,'record':None}; return
        r=allr[rid]; traces[key]={'note':note,'world':worlds.get(rid),'record':r,
            'arm_summaries':{a:{k:v for k,v in x.items() if k not in ('challenge_log','challenge_head')} for a,x in r.get('arms',{}).items()}}
    # categories
    adapt_caught_fixed_missed=[rid for rid,r in new.items() if r.get('arms',{}).get('fixed_84_16',{}).get('verifier_verdict')=='PASSED_TESTS' and r.get('arms',{}).get('adaptive_84_16',{}).get('verifier_verdict')=='REFUTED']
    fixed_caught_adapt_missed=[rid for rid,r in new.items() if r.get('arms',{}).get('fixed_84_16',{}).get('verifier_verdict')=='REFUTED' and r.get('arms',{}).get('adaptive_84_16',{}).get('verifier_verdict')=='PASSED_TESTS']
    both_pass_wrong=[rid for rid,r in new.items() if r.get('candidate_audit',{}).get('verdict')=='INCORRECT' and r.get('arms',{}).get('adaptive_84_16',{}).get('verifier_verdict')=='PASSED_TESTS' and r.get('arms',{}).get('fixed_84_16',{}).get('verifier_verdict')=='PASSED_TESTS']
    unresolved=[rid for rid,r in new.items() if r.get('candidate_audit',{}).get('verdict')=='UNRESOLVED']
    scope_cost=[rid for rid,r in new.items() if r.get('arms',{}).get('adaptive_84_16',{}).get('status')=='PASSED_TESTS' and r['arms']['adaptive_scoped_exact_84_16']['80']['answered'] < r['arms']['adaptive_84_16']['80']['answered']]
    other_pass_wrong=[rid for rid,r in new.items() if r.get('candidate_audit',{}).get('verdict')=='INCORRECT' and r.get('arms',{}).get('adaptive_84_16',{}).get('verifier_verdict')=='PASSED_TESTS' and r.get('arms',{}).get('adaptive_84_16',{}).get('80',{}).get('wrong',0)>0]
    add('01_adaptive_catches_fixed_misses', adapt_caught_fixed_missed[0] if adapt_caught_fixed_missed else None, f'Count={len(adapt_caught_fixed_missed)}; adaptive refused wrong model that fixed verifier passed; evidence needed = challenge chosen by adaptive (see adaptive challenge logs/counterexample).')
    add('02_fixed_catches_adaptive_misses', fixed_caught_adapt_missed[0] if fixed_caught_adapt_missed else None, f'Count={len(fixed_caught_adapt_missed)}; fixed verifier caught a wrong model that adaptive missed; challenge selection difference.')
    add('03_both_verifiers_pass_known_wrong', both_pass_wrong[0] if both_pass_wrong else None, f'Count={len(both_pass_wrong)}; independent audit INCORRECT while fixed+adaptive PASSED_TESTS; evidence would be an unexecuted distinguishing/collision suffix/reachable boundary beyond 16-action search/chosen pool.')
    add('04_adaptive_passes_wrong_with_errors', other_pass_wrong[0] if other_pass_wrong else None, f'Count={len(other_pass_wrong)}; adaptive passed a wrong model that emitted errors at80; challenge generation/approval scope or access insufficient.')
    add('05_audit_unresolved', unresolved[0] if unresolved else None, f'Count={len(unresolved)}; independent audit hit state/time/abstraction limit; behavioral correctness UNRESOLVED.')
    add('06_scoped_exact_coverage_cost', scope_cost[0] if scope_cost else None, f'Count={len(scope_cost)}; adaptive passed model; exact-history approval answers fewer steps than unscoped, exposing coverage cost of narrow approvals.')
    add('07_no_candidate_or_timeout', next((rid for rid,r in new.items() if not r.get('arms',{}).get('top_candidate_84',{}).get('status')=='PROVISIONAL' and r.get('candidate_audit',{}).get('verdict')=='NO_MODEL'),None), 'Count = NO_MODEL audit cases; learner produced no top candidate at84 actions; verifier arms UNKNOWN.')
    Path(OUT/'failure_traces.json').write_text(json.dumps(traces,indent=1,default=str))
    # stack regression trace
    from phase28.bench import worlds as W
    from phase30.env import IsolatedEnv
    from phase28.discovery import construct_phase28
    from phase30.candidates import FrozenCandidate
    from phase30.verifier import verify_adaptive
    from phase30.experiment import _candidate_alts
    w=next(x for x in W.suites()["fresh"] if x["family"]=="stack" and x["id"]=="b9f9b6232d8a8658053e")
    env=IsolatedEnv(w,100); res=construct_phase28(env,"opaque",mode="replay",strict=False,action_budget=84); env.closed=True
    cand=FrozenCandidate(res.model,env.labels()); e2=env.clone(); e2.closed=False
    alts=_candidate_alts(res,env.labels(),env.observe_state(env.initial())[0])
    out=verify_adaptive(e2,cand,alts,16)
    Path(OUT/"stack_bda_regression.json").write_text(json.dumps({"world":w,"predicted_bda":cand.trace((),(1,3,0)),"true_bda":W.trace(w,[1,3,0]),"verifier":out},indent=1,default=str))
    print("wrote traces",len(traces))

if __name__ == "__main__":
    main()
