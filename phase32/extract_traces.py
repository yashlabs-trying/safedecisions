from __future__ import annotations
import json, sys
from pathlib import Path
from collections import Counter
from phase28.bench import worlds
from phase32.experiment import run_world, late_trigger_worlds, _late_pair_tick
from phase32.discovery import run_baseline_active, run_arm_b, run_arm_c, LABELS
RAW=Path('reports/phase32-compositional-rule-discovery/raw/final'); OUT=Path('reports/phase32-compositional-rule-discovery/traces'); OUT.mkdir(parents=True,exist_ok=True)
def rows(name): return [json.loads(l) for l in (RAW/f'{name}.jsonl').read_text().splitlines() if l.strip()]
def slim(r):
    out={k:v for k,v in r.items() if k not in ('probes',)}
    for a in 'ABC':
        if a in out and isinstance(out[a],dict):
            out[a]={k:v for k,v in out[a].items() if k!='probes'}
    return out
hist=rows('historical150'); fresh=rows('fresh_targets'); full=rows('full840')
cats={}
# 1 newly solved composition
newly=[r for r in hist if r['A'].get('audit',{}).get('available') is False and r['C']['audit'].get('selected_correct')]
cats['01_newly_solved_composition']={'count':len(newly),'note':'Historical150 world: baseline had no candidate/correct candidate; Arm C retained and selected behaviorally correct compositional candidate and passed both rollouts.','example':slim(newly[0]) if newly else None}
# 2 remaining all-wrong pool (fresh/full)
allwrong=[r for r in full if r['B'].get('pool_size',0)>0 and not r['B']['audit']['available'] and not r['B']['audit']['audit_unresolved']]
cats['02_remaining_all_wrong_pool']={'count':len(allwrong),'note':'Full840 world where Arm B had candidates in pool but independent reachable-state audit found none correct. Representative late-trigger/generic old-family cases cannot be expressed by bounded two-component grammar (or representation expressibility unresolved).','example':slim(allwrong[0]) if allwrong else None,'example_ids':[r['id'] for r in allwrong[:12]]}
# 3 wrong selection despite correct survivor
wrongsel=[r for r in fresh if r['B']['audit']['available'] and not r['B']['audit']['selected_correct']]
wrongsel_solved=[r for r in wrongsel if r['C']['audit']['selected_correct']]
wrongsel_still=[r for r in wrongsel if not r['C']['audit']['selected_correct']]
cats['03_wrong_selection_despite_correct_survivor']={'count':len(wrongsel),'note':'Correct candidate survived evidence but selector picked wrong ranked candidate. Example with C solving it shows affordable history-sensitive probes distinguished; example where C still wrong shows residual selection/evidence gap. Q1 representation expressible: yes (correct candidate verified by oracle); Q2 search retained: yes (audit rank>1); Q3 affordable distinguishing sequence: for C-solved example yes executed within 100 actions; for unsolved example not found in remaining probe budget / not logged as decisive.','example_solved_by_C':slim(wrongsel_solved[0]) if wrongsel_solved else None,'example_still_wrong_C':slim(wrongsel_still[0]) if wrongsel_still else None}
# 4 regression
regs=[r for r in full if r['A']['metrics']['80']['exact'] and not r['C']['metrics']['80']['exact']]
cats['04_regression']={'count':len(regs),'note':'Full840 worlds solved at80 by baseline Active but not by Arm C (usually history-sensitive probing replaced baseline challenge schedule on familiar old families). Example included; all regressed ids listed in analysis.json paired entries.','example':slim(regs[0]) if regs else None,'example_ids':[r['id'] for r in regs[:12]]}
# 5 justified unknown
just=[r for r in hist if r['A'].get('status')=='UNKNOWN' and not r['A'].get('pool_size',0)]
cats['05_justified_unknown_baseline']={'count':len(just),'note':'Baseline Active refused (no candidate) on worlds whose mechanism was outside its grammar; this is an honest UNKNOWN, not a confident wrong prediction. On late-trigger pair baseline A also returns UNKNOWN/emits nothing; B/C instead emit confident predictions that are wrong at step102 on variant A.','example':slim(just[0]) if just else None}
# late trigger detailed replay
late=[]
for w in late_trigger_worlds():
    rec=run_world(w,'late_detail')
    envA,resA,cpuA=run_baseline_active(w,tickfn=_late_pair_tick)
    predA=[list(resA.rollout(LABELS[a] for a in tape)) for tape in worlds.W.tapes(w)]
    tickfn=_late_pair_tick
    tapes=worlds.W.tapes(w); truth=[]
    for t in tapes:
        z=tuple(w['init']); ys=[]
        for a in t: z=tickfn(w,z,a); ys.append(z[0])
        truth.append(ys)
    def first_div(preds,truth):
        for ti,(p,y) in enumerate(zip(preds,truth)):
            for i,(a,b) in enumerate(zip(p,y)):
                if a!=b: return {'tape':ti,'step':i+1,'predicted':a,'observed':b,'kind':'incorrect_confident'}
            if len(p)<len(y): return {'tape':ti,'step':len(p)+1,'predicted':None,'observed':y[len(p)],'kind':'UNKNOWN_prefix_stop'}
        return None
    # reconstruct B/C predictions via selected descriptor rollout? stored digest only; rerun quick rollout_model not stored desc model; use raw example metrics plus evidence equality; replay B/C selected model from descriptor via oracle decode
    from phase32.oracle import decode
    def pred_from_desc(desc):
        if desc is None: return [[],[]]
        mem,step=decode(desc,w['init'][0]); outs=[]
        for t in tapes:
            st=mem; o=[]
            for a in t: st,y=step(st,a); o.append(y)
            outs.append(o)
        return outs
    predB=pred_from_desc(rec.get('B',{}).get('selected_descriptor')); predC=pred_from_desc(rec.get('C',{}).get('selected_descriptor'))
    late.append({'id':w['id'],'pair_index':w.get('pair_index'),'variant':w['variant'],'A_status':resA.status,'A_actions':len(envA.edges),'A_first_divergence':first_div(predA,truth),'B_first_divergence':first_div(predB,truth),'C_first_divergence':first_div(predC,truth),'B_metrics':rec.get('B',{}).get('metrics'),'C_metrics':rec.get('C',{}).get('metrics'),'A_evidence_digest':rec.get('A',{}).get('evidence_digest'),'B_evidence_digest':rec.get('B',{}).get('evidence_digest'),'C_evidence_digest':rec.get('C',{}).get('evidence_digest'),'selected_desc_B':rec.get('B',{}).get('selected_descriptor'),'selected_desc_C':rec.get('C',{}).get('selected_descriptor')})
# check pair evidence identical across variants
pairs={}
for r in late:
    key=r['pair_index']; pairs.setdefault(key,{})[r['variant']]=r
paircheck={}
for k,d in sorted(pairs.items()):
    a,b=d.get('A'),d.get('B')
    if a and b:
        paircheck[str(k)]={'A_evidence_equal_across_pair':a['A_evidence_digest']==b['A_evidence_digest'],'B_evidence_equal_across_pair':a['B_evidence_digest']==b['B_evidence_digest'],'C_evidence_equal_across_pair':a['C_evidence_digest']==b['C_evidence_digest']}
(OUT/'late_trigger_details.json').write_text(json.dumps({'pairs':late,'pair_checks':paircheck,'note':'Late-trigger pair outputs identical for every action sequence length<=101; first divergence is step102 on variant A. B/C emit confident predictions at step102 (incorrect on A); baseline A emits nothing (UNKNOWN). No arm emits UNKNOWN at step102 after selecting B/C candidates.'},indent=1,default=str))
cats['06_late_trigger_pair']={'count':len(late),'note':'Detailed first divergence and evidence equality in late_trigger_details.json; baseline A UNKNOWN/no output; B/C identical evidence in pair and confident wrong at step102 on variant A.','pair_checks':paircheck}
# shared evidence repeated determinism / accounting summary from raw
cats['07_accounting_determinism_check']={'note':'All raw actions<=100 (A/B/C); test_phase32 checks deterministic replay, snapshot branching charged only new real steps and evidence paths match isolated truth. Hash of B/A evidence per world identical by construction (B replays A edges).','all_actions_leq100':all(all(r[a]['actions']<=100 for a in 'ABC') for S in (hist,fresh,full) for r in S),'B_replays_A_identical_evidence':all(r['A'].get('evidence_digest')==r['B'].get('evidence_digest') for S in (hist,fresh,full) for r in S)}
(OUT/'failure_traces.json').write_text(json.dumps(cats,indent=1,default=str))
print('wrote cats', {k:v.get('count') for k,v in cats.items()}); print('late paircheck',paircheck)
for r in late:
    print(r['id'],r['variant'],'A',r['A_first_divergence'],'B',r['B_first_divergence'],'C',r['C_first_divergence'])
