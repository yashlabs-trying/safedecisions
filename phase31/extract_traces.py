from __future__ import annotations
import json, hashlib
from pathlib import Path
from collections import Counter
from phase28.bench import worlds
from phase28.discovery import construct_phase28
from phase31.env31 import Phase31Env
from phase30.candidates import FrozenCandidate
from phase30.experiment import _candidate_alts
from phase31.verifier import verify_sequential
from phase31.fresh_worlds import phase31_fresh_worlds
RAW=Path('reports/phase31-action-verification/raw/final'); OUT=Path('reports/phase31-action-verification/traces'); OUT.mkdir(parents=True,exist_ok=True)
def rows(name): return [json.loads(l) for l in (RAW/f'{name}.jsonl').read_text().splitlines() if l.strip()]
fresh=rows('fresh'); newfam=rows('new_families')
def slim(r):
    return {k:v for k,v in r.items() if k!='trace'}
def verdict(r,arm):
    a=r.get('arms',{}).get(arm,{}); return a.get('verifier_verdict') if a.get('verifier_verdict') is not None else a.get('status')
cat={}
def add(name,selected,note): cat[name]={'count':len(selected),'note':note,'example':slim(selected[0]) if selected else None}
seq_more=[r for r in fresh if verdict(r,'phase30_adaptive_84_16')=='PASSED_TESTS' and verdict(r,'seq_phase30_approval_84_16')=='REFUTED']
p30_more=[r for r in fresh if verdict(r,'phase30_adaptive_84_16')=='REFUTED' and verdict(r,'seq_phase30_approval_84_16')=='PASSED_TESTS']
both_pass_wrong=[r for r in fresh if r.get('candidate_audit',{}).get('verdict')=='INCORRECT' and verdict(r,'phase31_full_84_16')=='PASSED_TESTS']
full_err=[r for r in fresh if r.get('arms',{}).get('phase31_full_84_16',{}).get('80',{}).get('wrong',0)>0]
unres=[r for r in fresh if r.get('candidate_audit',{}).get('verdict')=='UNRESOLVED']
nomodel=[r for r in fresh if r.get('candidate_audit',{}).get('verdict')=='NO_MODEL']
famref=[r for r in newfam if verdict(r,'phase31_full_84_16')=='REFUTED']
add('01_sequential_catches_phase30_missed',seq_more,'Sequential probing refuted a candidate that Phase30 adaptive passed; distinguishing probe was selected and executed within budget. Why other chose it: sequential ranking/queue + outcome-driven stop; approval Phase30 unscoped would have emitted; Phase31 full with action-specific claims revokes after witness.')
add('02_phase30_catches_sequential_missed',p30_more,'Phase30 adaptive refuted while sequential passed; sequential chose another ranked probe first and ran out of budget/queue. Distinguishing experiment may have been reachable but was not prioritized; no decisive evidence in sequential ledger, so approval allowed candidate.')
add('03_both_pass_known_wrong',both_pass_wrong,'Both verifiers pass while independent reachable-pair audit finds INCORRECT; distinguishing evidence exists in audit but verifier pool/budget did not execute it. Action-state claim approves untested histories with same candidate state; requires per-action challenge on additional history or scope restriction.')
add('04_full_emits_wrong_on_untested_histories',full_err,'Full Phase31 emitted wrong open-loop answers; error occurs on untested histories after claim transfer, not on tested evidence histories. Approval rule: candidate-state action claim transfers across histories candidate treats same even when hidden env state differs; evidence that would distinguish is an executed multi-action/hidden-token challenge and refusing broader scope until validated on an additional history.')
add('05_audit_unresolved',unres,'Post-run audit hit state/time cap; correctness UNRESOLVED, not counted as wrong or correct.')
add('06_no_candidate_no_model',nomodel,'No frozen top candidate after84; verifier UNKNOWN upstream discovery bottleneck; action claims not applicable.')
add('07_new_families_verifier_refuted',famref,'New token_ledger/residue_gate families: top84 provisional on5 worlds and independently audited INCORRECT; every verifier refuted all5 within <=16 actions; strict strict-gate UNKNOWN on all40, 35 no-model. No emitted predictions/coverage in verifier arms.')
# exact gate stats
exact=Counter(); full=Counter()
for r in fresh:
    e=r.get('arms',{}).get('phase31_exact_history_84_16',{}); f=r.get('arms',{}).get('phase31_full_84_16',{})
    exact['answered80']+=e.get('80',{}).get('answered',0); exact['wrong80']+=e.get('80',{}).get('wrong',0)
    full['answered80']+=f.get('80',{}).get('answered',0); full['wrong80']+=f.get('80',{}).get('wrong',0)
cat['08_exact_history_gate']={'count':len(fresh),'note':'Conservative exact-history gate: zero observed wrong predictions at80 but only4.744% coverage (3188 answered); full Phase31 action-state claims20.07% coverage with558 wrong/13487. Exact gate refuses all previously untested histories (0 untested answered).','stats':{'exact':dict(exact),'full':dict(full)}}
# hashes matching shared candidate/probes
hashcheck={'phase30_probes_share_C_E':all(r['arms']['phase30_adaptive_84_16'].get('probe_digest')==r['arms']['phase31_claims_phase30_probes_84_16'].get('probe_digest') for r in fresh),
           'sequential_probes_share_D_F_G':all(r['arms']['seq_phase30_approval_84_16'].get('probe_digest')==r['arms']['phase31_full_84_16'].get('probe_digest')==r['arms']['phase31_exact_history_84_16'].get('probe_digest') for r in fresh),
           'candidate_version_same_all':len(set(str(r.get('candidate_version')) for r in fresh))}
cat['09_shared_probe_candidate_hashes']={'note':'Shared arms identical candidate versions and probe digests on every fresh world.','check':hashcheck}
# stack bda regression
w=next(x for x in worlds.suites()['fresh'] if x['family']=='stack' and x['id']=='b9f9b6232d8a8658053e')
env=Phase31Env(w,100); res=construct_phase28(env,'opaque',mode='replay',strict=False,action_budget=84); env.closed=True
cand=FrozenCandidate(res.model,env.labels()); alts=_candidate_alts(res,env.labels(),env.observe_state(env.initial())[0])
e2=env.clone(); e2.closed=False; out=verify_sequential(e2,cand,alts,16)
stack={'world':w,'predicted_bda':list(cand.trace((),(1,3,0))),'true_bda':worlds.trace(w,[1,3,0]),'sequential_verdict':out['verdict'],'counterexample':out['counterexample'],'n_rounds':out['n_rounds'],'actions_verification':out['actions_verification'],'all_agree_probes':out['all_agree_probes_executed'],'note':'Known b->d->a stack failure; Phase31 sequential verifier catches within16 real actions.'}
(OUT/'stack_bda_regression.json').write_text(json.dumps(stack,indent=1,default=str))
(OUT/'failure_traces.json').write_text(json.dumps(cat,indent=1,default=str))
print('wrote failure categories', {k:v.get('count') for k,v in cat.items()}); print('stack',stack['sequential_verdict'],stack['counterexample'])
